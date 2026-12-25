"""The catalog: signed records describing works, and signed collections.

The catalog is the library's card index. Anyone may publish a record for
a work; the record is signed with the curator's local key, so a reader
can see *who* vouches for this description and follow curators whose
judgement they trust. Two records may describe the same work (different
curators, corrected metadata, another edition) — the work itself is
still identified only by its content hash.

A collection is a signed, ordered list of works: a reading list, a
preservation pledge ("this node keeps these"), a syllabus. Readers
choose which collections to follow; nobody's collection is canonical.
A curator updates a list by signing a new version in the same series
(see Collection); shelves keep the history and follow the newest
version, never a replayed old one.

Editions link to each other with ``edition_of`` (the work ID of another
edition), so a reader who finds the 1911 printing can walk to the 1923
one without any central authority declaring them the same book.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import time
import unicodedata
from dataclasses import asdict, dataclass, field

from .identity import Identity, pseudonym_for, verify_signature
from .work import MAX_CHUNK_COUNT, MAX_WORK_SIZE, Manifest, is_hex, is_valid_work_id

KNOWN_FORMATS = {"pdf", "epub", "txt", "md"}

# Article kinds: a work may be declared an article of one of
# these kinds by the record that catalogues it. "" is an ordinary
# work (a book). The kind is signed metadata like the title: the
# signer claims it, readers filter by it, nobody central assigns
# it. Records signed before kinds existed omit the field from
# their payload (see unsigned_payload), so they still verify.
ARTICLE_KINDS = ("opinion", "legal", "academic")
WORK_KINDS = ("",) + ARTICLE_KINDS

# Ingest limits for untrusted records and collections. A signature
# proves who signed a record, not that its fields are sane: without
# bounds, one signed record with a 5 MB title (or a collection with
# 200,000 entries) is replicated and stored by every node that syncs,
# and wrong-typed fields (a numeric title, tags as one string) crash
# search on every node that accepted them. Validation therefore runs
# before signature checking, and verify() includes it.
MAX_TEXT_FIELD = 2_000  # title, author, edition, license, provenance
MAX_SHORT_FIELD = 200  # language, isbn, doi, format
MAX_TAGS = 64
MAX_TAG_LENGTH = 200
MAX_COLLECTION_NAME = 500
MAX_COLLECTION_DESCRIPTION = 5_000
MAX_COLLECTION_WORKS = 10_000
MAX_CREATED_AT = 4_102_444_800  # 2100-01-01 UTC
MAX_COLLECTION_VERSION = 1_000_000
# A record's year is one signed integer: a negative year is BC
# (-44 is 44 BC), a positive one AD.  The bounds have carried
# ancient works since the format existed -- search filters and the
# year sort order them as they are -- so no record changes shape
# when a door learns to say so.
MIN_YEAR = -5_000
MAX_YEAR = 2_200


def year_signing_problem(year: int | None) -> str:
    """Why this year must not be signed now, or "" when it may be.

    A signing-door check, deliberately stricter than ingest
    validation: there is no year 0 in the civil calendar, but a
    record signed with 0 while a door stood open still verifies
    everywhere it already travelled.  Refusing it on ingest would
    make held records vanish; refusing it at the door only stops
    the next one.
    """
    if year is None:
        return ""
    if year == 0:
        return ("there is no year 0: -44 is 44 BC and 44 is AD 44; "
                "leave the year out if you do not know it")
    if not MIN_YEAR <= year <= MAX_YEAR:
        return (f"the year {year} is outside what a catalog record "
                f"can state ({MIN_YEAR} to {MAX_YEAR}, a negative "
                "year being BC); check it, or leave the year out")
    return ""


# One year a person typed, whole field or nothing.  A file's date
# field is read loosely elsewhere (metadata.py: "2020 reprint of a
# 44 BC text" is dated 2020), but a person at a form can be asked
# again, so here a range, a circa, or trailing words are refused
# rather than guessed into a signed exact year.  The era marks are
# the unequivocal ones the metadata reader already knows, plus
# their AD counterparts; "a.C." keeps its dot, so no ordinary word
# can flip a sign.
_TYPED_YEAR = re.compile(
    r"^\s*([+\-\u2212]?\d{1,6})\s*"
    r"(?:(?P<bc>b\.?\s*c\.?(?:\s*e\.?)?|a\.\s*e\.\s*c\.?|a\.\s*c\.?"
    r"|antes\s+de\s+cristo|before\s+christ)"
    r"|(?P<ad>d\.\s*c\.?|a\.?\s*d\.?|c\.?\s*e\.?"
    r"|depois\s+de\s+cristo))?\s*$",
    re.I)


def parse_typed_year(text: str) -> int | None:
    """The signed year one typed field states, or None.

    ``"44 a.C."``, ``"44 BC"`` and ``"-44"`` are the same -44 the
    record has always carried; an already negative year is never
    flipped back, and a negative year called AD contradicts itself
    and states nothing.  Year 0 comes back as 0, so the door that
    asked can say why there is none; bounds are likewise the
    caller's to name (:func:`year_signing_problem`, a filter's own).
    Blank is the caller's too -- it usually means "not stated".
    """
    match = _TYPED_YEAR.match(text or "")
    if not match:
        return None
    year = int(match.group(1).replace("\u2212", "-"))
    if match.group("bc") and year > 0:
        year = -year
    elif match.group("ad") and year < 0:
        return None
    return year


def year_words(year: int | None, bc: str = "BC") -> str:
    """A record's year as a person reads it: -44 is 44 BC (or, with
    ``bc="a.C."``, 44 a.C.), never a bare minus sign a reader has
    to decode.  No year (and the year 0 an older door let through)
    says nothing."""
    if not year:
        return ""
    return f"{-year} {bc}" if year < 0 else str(year)


def future_year_note(year: int | None,
                     current_year: int | None = None) -> str:
    """A named doubt about a year still to come, or "".

    Never a refusal: a work can be dated ahead on purpose, and one
    announced for next year is ordinary publishing, so next year
    passes without a word.  Past that, a future year is usually a
    producer's metadata mistake, and the person signing it is told
    before their key vouches for it.
    """
    if current_year is None:
        current_year = time.gmtime().tm_year
    if year is None or year <= current_year + 1:
        return ""
    return (f"the year {year} is in the future (it is "
            f"{current_year} now), which is usually a metadata "
            "mistake, though a work can be dated ahead on purpose")


def is_valid_collection_id(value: object) -> bool:
    return (isinstance(value, str) and value.startswith("cl1col-")
            and is_hex(value.removeprefix("cl1col-"), 64))


def is_valid_series_id(value: object) -> bool:
    """A collection series: the stable name of one curator's list
    across its signed versions. Scoped by the curator key, so the
    same series string under another key is a different list."""
    return (isinstance(value, str) and value.startswith("cl1ser-")
            and is_hex(value.removeprefix("cl1ser-"), 32))


def new_series_id() -> str:
    return f"cl1ser-{secrets.token_hex(16)}"


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _text(value: object, limit: int, *, multiline: bool = False) -> bool:
    """Bounded text with no terminal or direction controls.

    Catalog fields are untrusted even when signed: they are printed
    in terminals and shown in the reader on every shelf that syncs
    them. An escape sequence in a title could repaint the operator's
    screen (clear it, forge lines, set a window title or clipboard
    through OSC), and a bidirectional override could make a title or
    author read as something it is not. Both are refused here, at
    ingest, rather than relying on every display to sanitize.

    What stays allowed: ordinary Unicode spaces (a non-breaking
    space in a French title is not an attack) and the zero-width
    joiner/non-joiner that Indic and Persian/Arabic script and
    emoji sequences legitimately need. Long fields (license,
    provenance, a collection description) may also carry newlines
    and tabs; single-line fields may not.
    """
    if not isinstance(value, str) or len(value) > limit:
        return False
    for char in value:
        if char in "\u200c\u200d":
            continue
        if multiline and char in "\n\t":
            continue
        if unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp"):
            return False
    return True


def _visible(value: str) -> bool:
    """At least one character a reader can actually see: a title or
    name made only of spaces and joiners is a blank card that still
    occupies the catalog."""
    return any(char.isprintable() and not char.isspace()
               for char in value)


def title_author_key(title: object,
                     author: object) -> tuple[str, str] | None:
    """A resemblance key for one record, or ``None``.

    Title and author are folded the way a reader eyeballs them:
    accents dropped, case folded, and punctuation and spacing
    collapsed to single spaces, so "DOM CASMURRO!" by "machado
    de assis" resembles "Dom Casmurro" by "Machado de Assis".
    Nothing cleverer is attempted -- an inverted author
    ("Assis, Machado de"), a subtitle one curator kept and
    another dropped, or a translated title do not match, because
    guessing at those would claim a kinship the signed records
    never stated. A blank (or punctuation-only) title or author
    has no key at all: without an author on both sides a shared
    title like "Poesias" says nothing, so such records are never
    pointed at each other. The key only ever groups records for
    an honest "same title and author" hint; it is not identity,
    never merges works, and is no substitute for the signed
    ``edition_of`` link.
    """
    def fold(value: object) -> str:
        if not isinstance(value, str):
            return ""
        plain = "".join(
            char for char in unicodedata.normalize("NFKD", value)
            if not unicodedata.combining(char)).casefold()
        return " ".join("".join(
            char if char.isalnum() else " "
            for char in plain).split())

    folded_title, folded_author = fold(title), fold(author)
    if not folded_title or not folded_author:
        return None
    return (folded_title, folded_author)


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _record_id(prefix: str, payload: dict) -> str:
    return f"{prefix}-{hashlib.sha256(_canonical(payload)).hexdigest()}"


@dataclass
class CatalogRecord:
    """A signed description of one work. ``author`` is bibliographic
    metadata about the work, not an account: the signer is the curator."""

    work_id: str
    title: str
    author: str = ""
    year: int | None = None
    language: str = ""
    edition: str = ""
    isbn: str = ""
    doi: str = ""
    license: str = ""
    provenance: str = ""
    tags: list[str] = field(default_factory=list)
    format: str = ""
    size: int = 0
    merkle_root: str = ""
    chunk_count: int = 0
    edition_of: str = ""  # work_id of another edition of the same work
    kind: str = ""  # "" book, or one of ARTICLE_KINDS
    curator: str = ""  # public key hex of the signer
    created_at: int = 0
    signature: str = ""  # hex

    def unsigned_payload(self) -> dict:
        payload = asdict(self)
        payload.pop("signature")
        if not payload["kind"]:
            # A book record signs exactly the payload it signed
            # before kinds existed, so old records still verify
            # and keep their IDs.
            payload.pop("kind")
        return payload

    @property
    def is_article(self) -> bool:
        return self.kind in ARTICLE_KINDS

    @property
    def record_id(self) -> str:
        return _record_id("cl1rec", self.unsigned_payload())

    @property
    def curator_pseudonym(self) -> str:
        return pseudonym_for(self.curator) if self.curator else ""

    def sign_with(self, identity: Identity) -> "CatalogRecord":
        self.curator = identity.public_key_hex
        if not self.created_at:
            self.created_at = int(time.time())
        self.signature = identity.sign(_canonical(self.unsigned_payload())).hex()
        return self


    def validate(self) -> bool:
        """Structural sanity of an untrusted record (types and bounds).

        A record that fails is refused even if its signature is valid:
        the signer may be hostile or buggy, and every accepting node
        would otherwise store, replicate, and search over the damage.
        """
        if not is_valid_work_id(self.work_id):
            return False
        if not _text(self.title, MAX_TEXT_FIELD) or not _visible(self.title):
            return False
        for value in (self.author, self.edition):
            if not _text(value, MAX_TEXT_FIELD):
                return False
        for value in (self.license, self.provenance):
            if not _text(value, MAX_TEXT_FIELD, multiline=True):
                return False
        for value in (self.language, self.isbn, self.doi, self.format):
            if not _text(value, MAX_SHORT_FIELD):
                return False
        # Year 0 passes here on purpose: see year_signing_problem.
        if self.year is not None and not (_is_int(self.year) and MIN_YEAR <= self.year <= MAX_YEAR):
            return False
        if not isinstance(self.tags, list) or len(self.tags) > MAX_TAGS:
            return False
        if not all(_text(tag, MAX_TAG_LENGTH) and _visible(tag)
                   for tag in self.tags):
            return False
        if not _is_int(self.size) or not 0 <= self.size <= MAX_WORK_SIZE:
            return False
        if not _is_int(self.chunk_count) or not 0 <= self.chunk_count <= MAX_CHUNK_COUNT:
            return False
        if (self.size == 0) != (self.chunk_count == 0):
            return False
        if self.chunk_count and not is_hex(self.merkle_root, 64):
            return False
        if not self.chunk_count and self.merkle_root not in ("",):
            # An empty work still has a Merkle root (hash of empty);
            # accept either that or an unset field, nothing else.
            if not is_hex(self.merkle_root, 64):
                return False
        if self.edition_of and not is_valid_work_id(self.edition_of):
            return False
        if self.kind not in WORK_KINDS:
            return False
        if not is_hex(self.curator, 64) or not is_hex(self.signature, 128):
            return False
        return _is_int(self.created_at) and 0 <= self.created_at <= MAX_CREATED_AT

    def field_problems(self) -> list[str]:
        """Why each signer-supplied field fails validation, named.

        ``validate`` answers only yes or no, which is the right
        question at ingest; at the signing door it leaves the
        person who typed the fields guessing which one to fix --
        a title with a line break and a hostile ANSI title met
        the same generic sentence (hidden clients on 0.41.0,
        tech F3). This names the field and the problem, in the
        technical English the terminal keeps as its labelled
        detail, for exactly the fields a signer supplies; the
        structural fields (work ID, size, hashes, signature) are
        the program's own and are not the typist's to fix. The
        accept/reject answer never changes: a record validates
        exactly when the full ``validate`` passes, and every
        problem named here is one of its checks."""
        problems: list[str] = []

        def check(name: str, value: object, limit: int, *,
                  multiline: bool = False, visible: bool = False):
            if not isinstance(value, str):
                problems.append(f"{name} is not text")
                return
            if len(value) > limit:
                problems.append(
                    f"{name} has {len(value)} characters, over the "
                    f"{limit}-character limit for the field")
                return
            for char in value:
                if char in "\u200c\u200d":
                    continue
                if multiline and char in "\n\t":
                    continue
                if unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp"):
                    if char in "\n\t\r":
                        problems.append(
                            f"{name} carries line breaks or tabs, "
                            f"which this field may not carry")
                    else:
                        problems.append(
                            f"{name} carries control or "
                            f"direction-override characters, which "
                            f"this field may not carry")
                    return
            if visible and not _visible(value):
                problems.append(
                    f"{name} is blank -- nothing a reader can see")

        check("title", self.title, MAX_TEXT_FIELD, visible=True)
        check("author", self.author, MAX_TEXT_FIELD)
        check("edition", self.edition, MAX_TEXT_FIELD)
        check("license", self.license, MAX_TEXT_FIELD, multiline=True)
        check("provenance", self.provenance, MAX_TEXT_FIELD,
              multiline=True)
        check("language", self.language, MAX_SHORT_FIELD)
        check("isbn", self.isbn, MAX_SHORT_FIELD)
        check("doi", self.doi, MAX_SHORT_FIELD)
        check("format", self.format, MAX_SHORT_FIELD)
        if self.year is not None and not (
                _is_int(self.year)
                and MIN_YEAR <= self.year <= MAX_YEAR):
            problems.append(
                f"year is not a whole year between {MIN_YEAR} "
                f"and {MAX_YEAR}")
        if not isinstance(self.tags, list):
            problems.append("tags is not a list")
        elif len(self.tags) > MAX_TAGS:
            problems.append(
                f"tags has {len(self.tags)} entries, over the "
                f"{MAX_TAGS}-tag limit")
        else:
            for index, tag in enumerate(self.tags):
                before = len(problems)
                check(f"tags[{index}]", tag, MAX_TAG_LENGTH,
                      visible=True)
                if len(problems) > before:
                    break
        return problems

    def verify(self) -> bool:
        if not self.validate():
            return False
        signature = bytes.fromhex(self.signature)
        return verify_signature(self.curator, _canonical(self.unsigned_payload()), signature)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["record_id"] = self.record_id
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "CatalogRecord":
        fields = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**fields)


def record_for_work(
    manifest: Manifest,
    identity: Identity,
    *,
    title: str,
    author: str = "",
    year: int | None = None,
    language: str = "",
    edition: str = "",
    isbn: str = "",
    doi: str = "",
    license: str = "",
    provenance: str = "",
    tags: list[str] | None = None,
    format: str = "",
    edition_of: str = "",
    kind: str = "",
    created_at: int = 0,
) -> CatalogRecord:
    """Build and sign a catalog record from a work's manifest."""
    record = CatalogRecord(
        work_id=manifest.work_id,
        title=title,
        author=author,
        year=year,
        language=language,
        edition=edition,
        isbn=isbn,
        doi=doi,
        license=license,
        provenance=provenance,
        tags=list(tags or []),
        format=format.lower().lstrip("."),
        size=manifest.size,
        merkle_root=manifest.merkle_root,
        chunk_count=manifest.chunk_count,
        edition_of=edition_of,
        kind=kind,
        created_at=created_at,
    )
    return record.sign_with(identity)


@dataclass
class Collection:
    """A signed, ordered list of work IDs curated by one key.

    Versioned collections carry a ``series`` (stable across updates),
    a ``version`` counting from 1, and ``previous`` (the collection
    ID this version replaces). An update is a new signed collection
    in the same series; shelves keep every version they have seen as
    history and treat the highest version as current, so replaying
    an old version can never roll a list back. Collections signed
    before versioning existed have none of the three fields (version
    0 here) and still verify: their payload omits the fields exactly
    as it did when they were signed.
    """

    name: str
    description: str = ""
    work_ids: list[str] = field(default_factory=list)
    curator: str = ""
    created_at: int = 0
    signature: str = ""
    series: str = ""
    version: int = 0
    previous: str = ""

    @property
    def is_versioned(self) -> bool:
        return bool(self.series)

    @property
    def follow_id(self) -> str:
        """What a follower puts in a pinning policy to track this
        list's current version: series *and* curator key. The bare
        series string is not enough — another key can copy it and
        sign its own list under it, and followers must never pin
        from the copy."""
        return f"{self.series}@{self.curator}" if self.series else ""

    def unsigned_payload(self) -> dict:
        payload = asdict(self)
        payload.pop("signature")
        if not self.series and not self.version and not self.previous:
            # Legacy collection: signed before these fields existed,
            # so they are not part of what was signed.
            for key in ("series", "version", "previous"):
                payload.pop(key)
        return payload

    @property
    def collection_id(self) -> str:
        return _record_id("cl1col", self.unsigned_payload())

    @property
    def curator_pseudonym(self) -> str:
        return pseudonym_for(self.curator) if self.curator else ""

    def sign_with(self, identity: Identity) -> "Collection":
        if not self.series and not self.version and not self.previous:
            # A newly signed collection starts a series at version 1.
            # (An update is constructed with its series/version/
            # previous already set; see Node.update_collection.)
            self.series = new_series_id()
            self.version = 1
        self.curator = identity.public_key_hex
        if not self.created_at:
            self.created_at = int(time.time())
        self.signature = identity.sign(_canonical(self.unsigned_payload())).hex()
        return self


    def validate(self) -> bool:
        """Structural sanity of an untrusted collection (see record)."""
        if not _text(self.name, MAX_COLLECTION_NAME) or not _visible(self.name):
            return False
        if not _text(self.description, MAX_COLLECTION_DESCRIPTION,
                     multiline=True):
            return False
        if not isinstance(self.work_ids, list) or len(self.work_ids) > MAX_COLLECTION_WORKS:
            return False
        if not all(is_valid_work_id(work_id) for work_id in self.work_ids):
            return False
        if not is_hex(self.curator, 64) or not is_hex(self.signature, 128):
            return False
        if not (_is_int(self.created_at)
                and 0 <= self.created_at <= MAX_CREATED_AT):
            return False
        if not self.series and not self.version and not self.previous:
            return True  # legacy, unversioned
        if not is_valid_series_id(self.series):
            return False
        if not (_is_int(self.version)
                and 1 <= self.version <= MAX_COLLECTION_VERSION):
            return False
        # Version 1 may name the legacy collection it succeeds;
        # later versions must name the version they replace.
        if self.version == 1:
            return not self.previous or is_valid_collection_id(self.previous)
        return is_valid_collection_id(self.previous)

    def verify(self) -> bool:
        if not self.validate():
            return False
        signature = bytes.fromhex(self.signature)
        return verify_signature(self.curator, _canonical(self.unsigned_payload()), signature)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["collection_id"] = self.collection_id
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Collection":
        fields = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**fields)
