"""Local search over the replicated catalog.

There is no search server. Every node holds a copy of the catalog
records it has accepted, and search runs over that local copy — so
search works offline, and no one can quietly remove a work from
everyone's results. The trade-off is honest: you only find what your
node (or the nodes it syncs with) has seen.

Besides free-text tokens, a search may carry facet filters
(:class:`SearchFilters`): language, format, tag, author, year range,
curator key, work kind (book, or article kind), and whether this shelf holds the work. Filters are
exact where the metadata is exact (language/format/curator) and
accent-insensitive where a person types words (tag, author). They
narrow the records the query ranks; with no query tokens at all,
filters alone browse the matching slice of the catalog, so "every
Portuguese PDF from before 1930 that I hold" is one search. Every
filtered field is curator-asserted metadata, so a filter finds what
curators claimed, not what the bytes prove — the curator key is the
exception, since it is the signature's own key.
"""

from __future__ import annotations

import re
import threading
import unicodedata
from collections import OrderedDict
from dataclasses import dataclass, field, replace as _replace
from typing import NamedTuple

from .catalog import ARTICLE_KINDS, CatalogRecord
from .i18n import own_tag_display
from .spelling import _old_spelling

# Kind filter values: "book" (no article kind), "article" (any
# article kind), or one exact article kind.
KIND_FILTERS = ("book", "article") + ARTICLE_KINDS

_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
_HEX = re.compile(r"[0-9a-f]+")
# A curator filter shorter than this matches too many keys to mean
# "this curator"; the CLI and reader show the full key, so a prefix
# is only a typing shortcut.
MIN_CURATOR_PREFIX = 8
MAX_FILTER_VALUES = 32
MAX_FILTER_LENGTH = 200
# Bounds for the in-memory catalog-search cache below. A sync may
# carry 100,000 records, so the entry bound covers a whole synced
# catalog of ordinary records; the character bound is what actually
# caps memory when records carry near-maximum fields (a 2,000-char
# title and author plus 64 tags of 200 chars each). Past either
# bound the least recently used entries are evicted and simply
# re-tokenized on their next search.
MAX_CACHED_SEARCH_RECORDS = 131_072
MAX_CACHED_SEARCH_CHARS = 32_000_000

_COMBINING_TABLE: dict[int, None] | None = None
_ASTRAL = re.compile(r"[^\u0000-\uffff]")


def _combining_table() -> dict[int, None]:
    """Translation table deleting every BMP combining mark, built
    once on first use so importing this module stays cheap."""
    global _COMBINING_TABLE
    table = _COMBINING_TABLE
    if table is None:
        table = {code: None for code in range(0x10000)
                 if unicodedata.combining(chr(code))}
        _COMBINING_TABLE = table
    return table


def _fold(text: str) -> str:
    """Lowercase and strip accents, so 'biblioteca' finds 'Biblioteca'
    and 'acao' finds 'ação'."""
    if text.isascii():
        # Exact fast path: NFKD leaves ASCII unchanged and ASCII has
        # no combining marks, so folding it is just lowercasing.
        # Full-text search folds word by word over millions of words;
        # most of them take this path.
        return text.lower()
    decomposed = unicodedata.normalize("NFKD", text.lower())
    # Deleting combining marks through a translation table is the
    # same filter as checking unicodedata.combining per character,
    # at C speed: catalog fields are untrusted and may carry
    # thousands of accented characters per record, and a per-
    # character Python loop made one search over a few hundred
    # near-maximum records cost most of a second, every time.
    folded = decomposed.translate(_combining_table())
    if _ASTRAL.search(folded):
        # Combining marks above the BMP are not in the table; they
        # are rare enough to filter the slow way when present.
        folded = "".join(c for c in folded
                         if not unicodedata.combining(c))
    return folded


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall(_fold(text))


_WORD_OR_APOSTROPHE = re.compile(r"[^\W_]+|['’ʼ]", re.UNICODE)
_ORDINAL = re.compile(r"(\d{1,4})[oa]")


def _apostrophe_words(folded: str) -> list[str]:
    """Every ``word'word`` run in folded text, marks included.

    Exactly what ``[^\\W_]+(?:['’ʼ][^\\W_]+)+`` found, found by
    walking the words and marks once instead: that pattern, over
    one long word with an apostrophe elsewhere in the field, made
    the engine retry from every character of the word — quadratic
    in a field a stranger signs (measured: a maximum-length title
    cost about a tenth of a second, a hundred such records most of
    fifteen seconds of a first search, and a synced catalog may
    carry far more). A run is a word joined to the next word by
    one mark, touching on both sides, as often as that repeats."""
    pieces = [(match.start(), match.end(), match.group())
              for match in _WORD_OR_APOSTROPHE.finditer(folded)]
    found = []
    index = 0
    while index < len(pieces):
        if pieces[index][2] in "'’ʼ":
            index += 1
            continue
        last = index
        while (last + 2 < len(pieces)
               and pieces[last + 1][2] in "'’ʼ"
               and pieces[last + 2][2] not in "'’ʼ"
               and pieces[last + 1][0] == pieces[last][1]
               and pieces[last + 2][0] == pieces[last + 1][1]):
            last += 2
        if last > index:
            found.append("".join(piece[2]
                                 for piece in pieces[index:last + 1]))
        index = last + 1
    return found


def _field_tokens(text: str) -> list[str]:
    """The words a record field answers to: its folded words, plus
    the forms ordinary typing produces. An apostrophe may be typed
    away, so ``d'Ávila`` also answers ``davila`` (measured: the
    glued spelling found nothing); an ordinal answers its bare
    number, so ``O 3º Ato`` -- folded ``3o`` -- also answers ``3``,
    as a whole word only, never as the start of 30 or of a year.
    Query tokens stay plain :func:`_tokens`, so a query spelled
    either way meets the field, and full-text search, which counts
    the book's own words, is untouched."""
    words = _tokens(text)
    if any(mark in text for mark in "'’ʼ"):
        for glued in _apostrophe_words(_fold(text)):
            words.append(re.sub(r"['’ʼ]", "", glued))
    for word in list(words):
        ordinal = _ORDINAL.fullmatch(word)
        if ordinal:
            words.append(ordinal.group(1))
    return words


# The license codes and names a person would type, and nothing
# else of a license. A license is a sentence -- "the author died
# in 1908, so a life-plus-70-years term has expired" -- and
# indexing its words would make a death year answer like a
# publication year and "died" return the shelf. The codes are the
# searchable fact: measured, "cc0" found none of the CC0 texts the
# shelf announces. "mit" needs its license beside it, since alone
# it is an ordinary German word.
_LICENSE_NAMES = (
    re.compile(r"\bcc0\b"),
    re.compile(r"\bcc[\s-]+by(?:[\s-]+(?:nc|nd|sa))*\b"),
    re.compile(r"\bcreative\s+commons\b"),
    re.compile(r"\bpublic\s+domain\b"),
    re.compile(r"\bdominio\s+publico\b"),
    re.compile(r"\b(?:agpl|lgpl|gfdl|gpl|mpl|bsd|unlicense|apache)\b"),
    re.compile(r"\bmit\s+(?:license|licenca)\b"
               r"|\b(?:license|licenca)\s+mit\b"),
)


def _license_words(license_text: str) -> list[str]:
    folded = _fold(license_text)
    return [word for pattern in _LICENSE_NAMES
            for match in pattern.findall(folded)
            for word in _TOKEN.findall(match)]


def license_filter_phrases(license_text: str) -> frozenset[str]:
    """The license codes and names stated, as whole filter values.

    The tag filter's honest synonym: ``cc0`` lives in a signed
    record's license, not in any tag, so ``tag=cc0`` used to return
    nothing on a shelf announcing CC0 texts. A whole code or name
    typed as a tag now meets the license field it really names --
    no record rewritten, no tag invented, and no bare word of the
    license sentence ("died", "1908", "dedication") ever matches,
    because only the codes and names above exist here. Public
    domain is deliberately absent: LIV's own tag already answers
    ``dominio-publico``/``public-domain`` in both languages, and
    routing it through licenses too would silently pull every CC0
    dedication into the classics' filter -- a changed denominator
    nobody asked for.
    """
    folded = _fold(license_text or "")
    phrases = set()
    for pattern in _LICENSE_NAMES:
        for match in pattern.findall(folded):
            phrase = _fold_tag(match)
            if phrase and phrase not in ("public domain",
                                         "dominio publico"):
                phrases.add(phrase)
    return frozenset(phrases)


class _RecordParts(NamedTuple):
    """One record prepared for searching: each weighted field as its
    distinct folded words joined by spaces and padded with a space
    at both ends, LIV's own tags (whole words only, see
    :func:`_build_parts`), and the folded tag set. A query token
    contains no space, so ``" " + token in joined`` is true exactly
    when the token begins one of the field's words, and
    ``" " + token + " "`` when it is one of them whole — word-start
    matching answered by one C substring search per field, never a
    scan inside words. Matching inside words is what made searching
    the starter shelf for "Eça" return every work on it: folded
    ``eca`` sits inside ``colecao``, the displayed starter tag, and
    ``arte`` inside the signed ``starter-commons`` code."""

    fields: tuple[tuple[int, str], ...]
    folded_tags: frozenset[str]
    chars: int
    whole_tag_words: str = ""
    license_words: str = ""
    # Per tag, (prefix-matched words, whole-word-only words), so
    # the tag filter can hold a value to one tag instead of letting
    # its words scatter across several.
    tags: tuple[tuple[str, str], ...] = ()
    # Whole license codes/names, the tag filter's synonym (see
    # license_filter_phrases); never a claim that a tag exists.
    license_tags: frozenset[str] = frozenset()


def _joined(words: list[str]) -> str:
    # Distinct words only: a repeated word cannot change whether a
    # token matches, and a hostile record repeating one word
    # thousands of times must not make every search scan them all.
    # The padding spaces are the word boundaries _match_kind looks
    # for, so the first and last words need no special case.
    distinct = dict.fromkeys(words)
    return " " + " ".join(distinct) + " " if distinct else ""


def _match_kind(token: str, text: str) -> int:
    """0 for no match, 1 when ``token`` begins a word of the padded
    ``text``, 2 when it is a whole word there.

    A one-character token matches only a whole word: "a" and "o"
    are real title words ("A Capital Federal", "O Cortiço") and a
    lone initial is a real author word, but as a prefix one letter
    begins a word in nearly every record, which returned the whole
    shelf with nothing said. Two characters already narrow, so
    prefixes start there ("do" still finds Dom Casmurro)."""
    if f" {token} " in text:
        return 2
    if len(token) > 1 and f" {token}" in text:
        return 1
    return 0


# The three search-only synonyms, measured by the hidden clients
# before they existed: ``poemas`` found nothing because the
# curated tag is ``poesia``, ``peça`` nothing because the tag is
# ``teatro``, ``índio`` nothing because the tags are ``indígena``
# and ``indianismo``. No rule of the language closes those three;
# only this closed list does, and every entry in it needs a
# measured case and a test -- candidates refused for lack of one
# stay out (``escravo`` -> ``escravidão``, ``verso`` ->
# ``poesia``, ``sertanejo`` -> ``sertão``, the last a trap: the
# curation refused that tag to one work on purpose). The word the
# reader types is never signed as a tag anywhere; the synonym
# lives in the search only, and it is named to the reader (see
# :func:`query_expansions`) because it is a different word, not
# the same word in another spelling.
_SEARCH_ALIASES = {
    "poema": "poesia",
    "peca": "teatro",
    "indio": "indigena",
}


def _singular_form(token: str) -> str | None:
    """The conservative singular of one folded token, or None.

    A closed table of endings, first match wins, each with the
    length guard that keeps the words it must never touch out:
    ``mães``/``pães`` (aes under 7), ``mais``/``pais`` -- pais is
    país -- (ais under 6), ``leis``/``reis`` (eis under 6),
    ``dois`` (ois under 6), ``bens`` (ns under 5), ``deus``,
    ``três``, ``país``, ``rios``, ``reis`` (a vowel plus s under
    5), and the singulars in -ês (``francês``, ``inglês``,
    ``japonês``: the es rule needs 8 letters, so no ``france`` is
    ever born). Declared misses, harmless because a derived form
    only ever matches a whole word (see :func:`_token_forms`):
    ``meses``, ``cores``, ``luzes`` derive nothing, ``lápis``,
    ``ônibus`` and ``vírus`` would derive a dead form no record
    carries, and names (``Assis``, ``Queirós``, ``Dinis``) derive
    dead forms too -- and the author filter never derives at all.
    One real collision, chosen with open eyes: ``sertões``
    derives ``sertão``, so it also shows a work tagged ``sertão``
    that is not Os Sertões; the expansion is named to the reader
    and the exact title still ranks first, because a derived form
    never earns the whole-word bonus. There is no general
    stemming, no gender, no verbs: unmeasured, and the risk is
    not this table's to take."""
    if len(token) >= 5 and token.endswith("oes"):
        return token[:-3] + "ao"
    if len(token) >= 7 and token.endswith("aes"):
        return token[:-3] + "ao"
    if len(token) >= 6 and token.endswith("ais"):
        return token[:-3] + "al"
    if len(token) >= 6 and token.endswith("eis"):
        return token[:-3] + "el"
    if len(token) >= 6 and token.endswith("ois"):
        return token[:-3] + "ol"
    if len(token) >= 5 and token.endswith("ns"):
        return token[:-2] + "m"
    if len(token) >= 6 and token.endswith(("res", "zes")):
        return token[:-2]
    if len(token) >= 8 and token.endswith("es"):
        return token[:-1]
    if len(token) >= 5 and token[-1] == "s" and token[-2] in "aiou":
        return token[:-1]
    return None


def _derived_form(token: str) -> str | None:
    """One token's semantic derivation, or None: its conservative
    singular, then the closed synonym list applied to that
    singular (``poemas`` -> ``poema`` -> ``poesia``,
    ``peças`` -> ``peça`` -> ``teatro``, ``índios`` ->
    ``índio`` -> ``indígena``). A token that already is a synonym
    key derives directly (``peça`` -> ``teatro``). At most one
    derived form per token, ever."""
    singular = _singular_form(token)
    base = singular if singular is not None else token
    derived = _SEARCH_ALIASES.get(base, singular)
    if derived is None or derived == token:
        return None
    return derived


def query_expansions(query: str) -> tuple[tuple[str, str], ...]:
    """The semantic expansions a catalog search for ``query``
    will also try, as (typed token, derived form) pairs, in the
    order typed, each token once.

    Accent and old spelling are the same word and stay silent, as
    they always have; a plural or a synonym is a different word,
    so it is named, never a silent guess: the reader and the CLI
    print these pairs as an "also searched for" line. The line
    says what was searched, which is true and cheap -- not that
    the expansion was needed for the results shown, which only a
    second strict search could know."""
    expansions: list[tuple[str, str]] = []
    seen: set[str] = set()
    for token in _tokens(query):
        if token in seen:
            continue
        seen.add(token)
        derived = _derived_form(token)
        if derived is not None:
            expansions.append((token, derived))
    return tuple(expansions)


def _token_forms(token: str, *, semantic: bool = True
                 ) -> tuple[tuple[str, bool], ...]:
    """The forms one query token answers to, each with whether it
    may match by word start: itself, plus its old-spelling folding
    when that differs, plus -- unless ``semantic`` is off -- its
    one semantic derivation (singular, then synonym).

    Old spelling is the same word, not a different one (the
    full-text search has folded it since its first slice), so the
    catalog folds it too, additively: the raw form always stays,
    which is what keeps an old-spelling prefix typed on purpose
    (``camill`` for Camillo, ``theo``) working exactly as before.
    Only a purely alphabetic token of 2-32 letters expands -- a
    token with a digit is an ISBN, a DOI, a year or a code like
    ``cc0`` and stays exact -- and a lone ``y`` expands too, since
    one letter already matches whole words only. Declared limit:
    a short old prefix against a modern record still misses
    (``theo``, ``athe``: the th rule needs six letters in the
    whole word, and loosening it would merge English words).

    A derived form is a different word, so it is held to whole
    words only -- ``contos`` deriving ``conto`` must not find
    "Contorno", nor ``casas`` "Casaco" -- and it never earns the
    whole-word ranking bonus (see :func:`_match_kind_forms`), so
    an exact match always ranks ahead of a derived one. The
    author filter passes ``semantic=False``: a name is not
    pluralised and has no synonym, so ``machados`` still finds
    nothing there. Full-text search derives nothing at all: a
    plural inside a book is a different occurrence, and its count
    must not lie."""
    forms: list[tuple[str, bool]] = [(token, True)]
    if token == "y" or (token.isalpha() and 2 <= len(token) <= 32):
        folded = _old_spelling(token)
        if folded != token and folded not in dict(forms):
            forms.append((folded, True))
        if semantic:
            derived = _derived_form(token)
            if derived is not None and derived not in dict(forms):
                forms.append((derived, False))
    return tuple(forms)


def _match_kind_forms(forms: tuple[tuple[str, bool], ...],
                      text: str) -> int:
    """The best :func:`_match_kind` over a token's forms.

    A form that may match by word start answers exactly as
    :func:`_match_kind` does. A derived form (word start off)
    answers 1 when it is a whole word of ``text`` and 0 otherwise:
    it matches, so the record counts, but it is never the 2 of a
    whole-word match, so it earns no whole-word bonus in the
    ranking and an exact match is never dethroned by a derived
    one."""
    best = 0
    for form, word_start in forms:
        if word_start:
            kind = _match_kind(form, text)
        else:
            kind = 1 if f" {form} " in text else 0
        if kind > best:
            best = kind
            if best == 2:
                break
    return best


def _with_old_forms(words: list[str]) -> list[str]:
    """Field words plus, for each, its old-spelling folding when
    different, so a record printed ``Dirceo`` also answers
    ``dirceu``. Additive only: every word the field answered
    before still answers, in the same place."""
    out = list(words)
    for word in words:
        if word.isalpha():
            folded = _old_spelling(word)
            if folded != word:
                out.append(folded)
    return out


def _fold_tag(tag: str) -> str:
    """One tag as the filter compares it: folded, with the
    separators a code uses (``public-domain``) and the spaces a
    person types (``domínio público``) meaning the same thing."""
    return " ".join(re.split(r"[-_\s]+", _fold(tag.strip()))).strip()


def _tag_words(tag: str) -> tuple[str, ...]:
    """A signed tag plus, for LIV's own tags, the Portuguese words
    the reader shows for it. The shelf displays ``clássico`` and
    ``domínio público`` while the signed codes stay ``classic``
    and ``public-domain``; indexing only the code made the words
    on screen find nothing, in the tag filter and in free text
    alike. A curator's own tag has no display words and is
    searched exactly as written."""
    shown = own_tag_display(tag)
    return (tag, shown) if shown else (tag,)


def _build_parts(record: CatalogRecord) -> _RecordParts:
    # A curator's own tag is specific -- "zzzsecreta",
    # "biblioteconomia" -- so it is searched as written, prefixes
    # included. LIV's own tags sit on nearly every work and the
    # card does not show them, so they answer whole words only, in
    # the Portuguese words shown and in the signed code alike:
    # measured on the published shelf, "dom" returned 35 works as
    # a prefix of the hidden ``domínio público`` tag, and "dom"
    # plus author "machado" returned 9, not Dom Casmurro alone;
    # the code already answered whole words only for the same
    # reason ("com" must not return every starter work). A whole
    # word typed on purpose -- "clássico", "domínio público",
    # "commons" -- still finds everything it names, because that
    # is what was asked. The tag filter holds a value to these
    # same rules, per tag, so the two ways of asking cannot split
    # again ("zzz" once found a work free and nothing filtered).
    curator_tags: list[str] = []
    own_tags: list[str] = []
    tags: list[tuple[str, str]] = []
    for tag in record.tags:
        shown = own_tag_display(tag)
        if shown:
            words = _field_tokens(shown) + _field_tokens(tag)
            own_tags.extend(words)
            tags.append(("", _joined(_with_old_forms(words))))
        else:
            words = _field_tokens(tag)
            curator_tags.extend(words)
            tags.append((_joined(_with_old_forms(words)), ""))
    fields = (
        (5, _joined(_with_old_forms(_field_tokens(record.title)))),
        (3, _joined(_with_old_forms(_field_tokens(record.author)))),
        (2, _joined(_with_old_forms(curator_tags))),
        # Only the edition's words fold old spelling here: the
        # rest of this field is language, format, ISBN, DOI and
        # year, which are codes and numbers, never spellings.
        (1, _joined(_field_tokens(" ".join([
            record.language, record.format,
            record.isbn, record.doi, str(record.year or ""),
        ])) + _with_old_forms(_field_tokens(record.edition)))),
    )
    # Distinct tags only: a record repeating one tag 64 times must
    # not prepare, or be walked, 64 times.
    tags = list(dict.fromkeys(tags))
    whole_tag_words = _joined(own_tags)
    license_words = _joined(_license_words(record.license))
    folded_tags = frozenset(
        _fold_tag(words) for tag in record.tags
        for words in _tag_words(tag))
    license_tags = license_filter_phrases(record.license)
    chars = (sum(len(text) for _, text in fields)
             + len(whole_tag_words) + len(license_words)
             + sum(len(a) + len(b) for a, b in tags)
             + sum(len(tag) for tag in folded_tags)
             + sum(len(tag) for tag in license_tags))
    return _RecordParts(fields, folded_tags, chars, whole_tag_words,
                        license_words, tuple(tags), license_tags)

# Prepared records, keyed by the exact field values they were built
# from, so a mutated or corrected record can never be searched as
# its earlier self. The key holds references to the record's own
# strings (whose hashes Python caches), not copies. Derived data
# only: never persisted, synced, or trusted for anything but speed.
_PARTS_CACHE: OrderedDict[tuple, _RecordParts] = OrderedDict()
_PARTS_CACHE_CHARS = 0
_PARTS_CACHE_LOCK = threading.Lock()


def _record_parts(record: CatalogRecord) -> _RecordParts:
    global _PARTS_CACHE_CHARS
    try:
        key = (record.title, record.author, tuple(record.tags),
               record.language, record.format, record.edition,
               record.isbn, record.doi, record.year, record.license)
        hash(key)
    except TypeError:
        # Unhashable field values (a record that never passed
        # validation): prepare it directly, cache nothing.
        return _build_parts(record)
    with _PARTS_CACHE_LOCK:
        parts = _PARTS_CACHE.get(key)
        if parts is not None:
            _PARTS_CACHE.move_to_end(key)
            return parts
    parts = _build_parts(record)
    if parts.chars > MAX_CACHED_SEARCH_CHARS:
        return parts
    with _PARTS_CACHE_LOCK:
        existing = _PARTS_CACHE.get(key)
        if existing is not None:
            _PARTS_CACHE.move_to_end(key)
            return existing
        _PARTS_CACHE[key] = parts
        _PARTS_CACHE_CHARS += parts.chars
        while (len(_PARTS_CACHE) > MAX_CACHED_SEARCH_RECORDS
               or _PARTS_CACHE_CHARS > MAX_CACHED_SEARCH_CHARS):
            _, evicted = _PARTS_CACHE.popitem(last=False)
            _PARTS_CACHE_CHARS -= evicted.chars
    return parts


def _clean_values(values: list[str] | tuple[str, ...], label: str) -> tuple[str, ...]:
    cleaned = []
    for value in values:
        if not isinstance(value, str):
            raise ValueError(f"{label} filter values must be text")
        value = value.strip()
        if not value:
            raise ValueError(f"{label} filter value must not be empty")
        if len(value) > MAX_FILTER_LENGTH:
            raise ValueError(f"{label} filter value is too long")
        if value not in cleaned:
            cleaned.append(value)
    if len(cleaned) > MAX_FILTER_VALUES:
        raise ValueError(f"too many {label} filter values")
    return tuple(cleaned)


# Language names a person actually types, in Portuguese and in the
# language itself, folded (no accents) -> primary tag. The reader
# field says "ex.: pt", but a hurried reader types "português" --
# and used to get a silent empty shelf for it.
_LANGUAGE_ALIASES = {
    "portugues": "pt", "portuguese": "pt", "brasileiro": "pt",
    "ingles": "en", "english": "en",
    "espanhol": "es", "espanol": "es", "spanish": "es",
    "frances": "fr", "francais": "fr", "french": "fr",
    "alemao": "de", "deutsch": "de", "german": "de",
    "italiano": "it", "italian": "it",
    "latim": "la", "latin": "la",
    "russo": "ru", "russian": "ru",
    "japones": "ja", "japanese": "ja",
    "chines": "zh", "chinese": "zh",
    "arabe": "ar", "arabic": "ar",
    "holandes": "nl", "dutch": "nl",
    "grego": "el", "greek": "el",
    "hebraico": "he", "hebrew": "he",
}


def _language_parts(value: str) -> tuple[str, str]:
    """(primary, region) for a stated language, alias-resolved.

    "português"/"Portuguese" -> ("pt", ""); "pt-BR" -> ("pt",
    "br"); a curator's free-text "Portuguese" on a record resolves
    the same way, so filter and record meet in the middle.
    """
    folded = _fold(value.strip()).replace("_", "-")
    if folded in _LANGUAGE_ALIASES:
        return (_LANGUAGE_ALIASES[folded], "")
    primary, _, region = folded.partition("-")
    return (_LANGUAGE_ALIASES.get(primary, primary), region)


def _language_matches(wanted: tuple[str, ...], stated: str) -> bool:
    primary, region = _language_parts(stated)
    if not primary:
        return False
    for value in wanted:
        want_primary, want_region = _language_parts(value)
        if want_primary != primary:
            continue
        # "pt" finds "pt-BR"; "pt-BR" finds a record stated just
        # "pt" (the classics are recorded that way) and "pt-BR",
        # but not "pt-PT" -- a stated different region is a
        # different claim.
        if not want_region or not region or want_region == region:
            return True
    return False


@dataclass(frozen=True)
class SearchFilters:
    """Facet filters narrowing a catalog search.

    Within one facet, any listed value matches (Portuguese *or*
    Spanish); across facets, every facet must match (Portuguese
    *and* PDF). ``held_work_ids`` is supplied by the node, never by
    the person searching: ``held_only`` keeps only works whose chunks
    this shelf actually holds. Construction validates eagerly, so a
    malformed filter is an error the caller reports, never a silent
    empty result that looks like "the library has nothing".
    """

    languages: tuple[str, ...] = ()
    formats: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    author: str = ""
    year_from: int | None = None
    year_to: int | None = None
    curator: str = ""
    kinds: tuple[str, ...] = ()
    held_only: bool = False
    held_work_ids: frozenset[str] = field(default=frozenset(), repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "languages",
                           tuple(v.lower() for v in
                                 _clean_values(self.languages, "language")))
        object.__setattr__(self, "formats",
                           tuple(v.lower().lstrip(".") for v in
                                 _clean_values(self.formats, "format")))
        object.__setattr__(self, "tags",
                           _clean_values(self.tags, "tag"))
        author = self.author.strip() if isinstance(self.author, str) else None
        if author is None or len(author) > MAX_FILTER_LENGTH:
            raise ValueError("author filter must be short text")
        object.__setattr__(self, "author", author)
        for label, year in (("year_from", self.year_from),
                            ("year_to", self.year_to)):
            if year is not None and (isinstance(year, bool)
                                     or not isinstance(year, int)
                                     or not -10000 <= year <= 10000):
                # Name the range, not just "must be a year":
                # 99999 IS a year a person can mean, and the old
                # sentence left them guessing what was wrong
                # (hidden clients on 0.42.0, tech F3-1).
                raise ValueError(
                    f"{label} must be a year between -10000 and "
                    f"10000 (a negative year is BC); {year!r} is "
                    f"not one")
        if (self.year_from is not None and self.year_to is not None
                and self.year_from > self.year_to):
            raise ValueError("year range is backwards: "
                             "year_from is after year_to")
        curator = self.curator.strip().lower() \
            if isinstance(self.curator, str) else None
        if curator is None or (curator and (
                len(curator) < MIN_CURATOR_PREFIX or len(curator) > 64
                or not _HEX.fullmatch(curator))):
            raise ValueError(
                "curator filter must be a curator public key or its "
                f"first {MIN_CURATOR_PREFIX}+ hex characters")
        object.__setattr__(self, "curator", curator)
        kinds = tuple(v.lower() for v in
                      _clean_values(self.kinds, "kind"))
        if any(k not in KIND_FILTERS for k in kinds):
            raise ValueError(
                "kind filter must be book, article, opinion, "
                "legal, or academic")
        object.__setattr__(self, "kinds", kinds)
        # Folded once here, not once per record examined: matches()
        # runs over the whole catalog, and rebuilding the wanted-tag
        # set and re-tokenizing the author filter for every record
        # made a filtered search pay that work catalog-size times.
        object.__setattr__(self, "_folded_tags",
                           frozenset(_fold_tag(tag) for tag in self.tags))
        object.__setattr__(self, "_tag_tokens",
                           tuple(tuple(_tokens(tag))
                                 for tag in self.tags))
        object.__setattr__(self, "_author_tokens",
                           tuple(_tokens(self.author)))

    @property
    def active(self) -> bool:
        return bool(self.languages or self.formats or self.tags
                    or self.author or self.year_from is not None
                    or self.year_to is not None or self.curator or self.kinds
                    or self.held_only)

    def _tags_match(self, parts: _RecordParts) -> bool:
        """One rule for the filter and free text: an exact tag in
        either form, or a value whose every word matches one tag
        the way free text would -- a curator tag by word starts
        ("zzz", "história" for ``história-local``), LIV's own
        shelf-wide tags by whole words only, so the filter cannot
        flood on "dom" where free text no longer does. Held to one
        tag, never scattered across several: no tag says "domínio
        inicial", although free text honestly finds those works."""
        if self._folded_tags & (parts.folded_tags
                                | parts.license_tags):
            # A real tag in either form, or a whole license code
            # or name ("cc0") meeting the
            # signed license field -- see license_filter_phrases.
            return True
        for tokens in self._tag_tokens:
            if not tokens:
                continue
            # Quick reject on the combined tag words before walking
            # the tags one by one over a whole catalog. A form of
            # the token as a whole word of the shelf-wide tags also
            # answers -- the same forms free text answers to, so
            # the filter and the search cannot split.
            if not all(_match_kind_forms(_token_forms(token),
                                         parts.fields[2][1])
                       or any(f" {form} " in parts.whole_tag_words
                              for form, _ in _token_forms(token))
                       for token in tokens):
                continue
            if any(all(_match_kind_forms(_token_forms(token), prefix)
                       or any(f" {form} " in whole
                              for form, _ in _token_forms(token))
                       for token in tokens)
                   for prefix, whole in parts.tags):
                return True
        return False

    def matches(self, record: CatalogRecord) -> bool:
        if self.languages and not _language_matches(
                self.languages, record.language):
            return False
        if self.formats and record.format.strip().lower().lstrip(".") \
                not in self.formats:
            return False
        if self.tags and not self._tags_match(_record_parts(record)):
            return False
        if self.author:
            # fields[1] is the author field's padded distinct words;
            # the filter matches word starts exactly as free text
            # does, so author "ado" no longer finds Machado from
            # inside his name and "mach" still does.
            author_text = _record_parts(record).fields[1][1]
            if not all(_match_kind_forms(
                    _token_forms(token, semantic=False), author_text)
                       for token in self._author_tokens):
                return False
        if self.year_from is not None or self.year_to is not None:
            # A record with no stated year is not inside any range:
            # guessing a year for it would invent metadata.
            if record.year is None:
                return False
            if self.year_from is not None and record.year < self.year_from:
                return False
            if self.year_to is not None and record.year > self.year_to:
                return False
        if self.curator and not record.curator.lower().startswith(
                self.curator):
            return False
        if self.kinds:
            kind = getattr(record, "kind", "") or ""
            matched = (
                ("book" in self.kinds and kind == "")
                or ("article" in self.kinds
                    and kind in ARTICLE_KINDS)
                or kind in self.kinds)
            if not matched:
                return False
        if self.held_only and record.work_id not in self.held_work_ids:
            return False
        return True


def search_records(
    records: list[CatalogRecord],
    query: str,
    limit: int = 50,
    filters: SearchFilters | None = None,
) -> list[CatalogRecord]:
    """Rank records matching every query token and every filter.

    Title matches weigh most, then author, then tags, then the rest of
    the metadata (language, format, edition, ISBN, DOI, year). A token
    matches a field when it begins one of the field's words — "mach"
    finds Machado, "eca" finds only Eça and never ``colecao`` — and
    a one-character token only when it is a whole word. LIV's own
    shelf-wide tags and license codes answer whole words only, so
    "dom" is Dom Casmurro alone, never every ``domínio público``
    tag, while "clássico" and "cc0" typed whole find what they
    name; a curator's specific tag keeps its prefixes. An
    apostrophe may be typed away ("davila") and an ordinal answers
    its bare number ("3" for ``3º``). Old Portuguese spelling is
    the same word, folded on both sides exactly as full-text
    search folds it (``dirceu`` finds the record printed
    ``Dirceo``, ``theatro`` a modern ``teatro``), additively, so
    every match above still matches. Field weight ranks first;
    among records of equal weight, the one matching more tokens as
    whole words comes before a prefix-only match. A plural also
    answers through its conservative singular and three measured
    synonyms answer through theirs (see :func:`_singular_form` and
    :data:`_SEARCH_ALIASES`): a derived form matches whole words
    only and never earns the whole-word bonus, and the expansion
    is named to the reader (:func:`query_expansions`) instead of
    passing as the word typed. There is no general stemming and
    no typo correction inside the search itself
    (:func:`suggest_query` only offers a corrected query on an
    empty result), and the middle of an ISBN no longer matches: its
    start, or the whole number, does. With no query tokens, active
    filters browse their slice in title order; with neither, the
    result is empty rather than the whole catalog.
    """
    if limit <= 0:
        return []
    query_tokens = _tokens(query)
    if not query_tokens and not (filters and filters.active):
        return []
    scored: list[tuple[int, int, str, CatalogRecord]] = []
    for record in records:
        if filters is not None and not filters.matches(record):
            continue
        if not query_tokens:
            scored.append((0, 0, record.title.lower(), record))
            continue
        # Prepared once per distinct record content and cached
        # (bounded, see _record_parts): re-folding and
        # re-tokenizing every title, author, and tag on every
        # search made a large catalog cost seconds per query in
        # the reader, repeatably, with nothing learned between
        # searches.
        parts = _record_parts(record)
        score = 0
        whole = 0
        matched_all = True
        for token in query_tokens:
            best = 0
            exact = False
            forms = _token_forms(token)
            for weight, text in parts.fields:
                kind = _match_kind_forms(forms, text)
                if kind:
                    best = max(best, weight)
                    exact = exact or kind == 2
            if parts.whole_tag_words \
                    and f" {token} " in parts.whole_tag_words:
                # One of LIV's own shelf-wide tags, whole word only,
                # at tag weight (see _build_parts).
                best = max(best, 2)
                exact = True
            if parts.license_words \
                    and f" {token} " in parts.license_words:
                # A license code or name ("cc0"), never the license
                # sentence (see _LICENSE_NAMES).
                best = max(best, 1)
                exact = True
            for form, word_start in forms:
                if word_start:
                    continue
                # A derived form (a plural's singular, a synonym)
                # also answers as a whole shelf-wide tag or license
                # word -- "clássicos" finds the ``clássico`` tag --
                # at the same weights but never as an exact match:
                # the whole-word bonus belongs to the word typed.
                if parts.whole_tag_words \
                        and f" {form} " in parts.whole_tag_words:
                    best = max(best, 2)
                if parts.license_words \
                        and f" {form} " in parts.license_words:
                    best = max(best, 1)
            if best == 0:
                matched_all = False
                break
            score += best
            whole += exact
        if matched_all:
            scored.append((score, whole, record.title.lower(), record))
    scored.sort(key=lambda item: (-item[0], -item[1], item[2]))
    return [record for _, _, _, record in scored[:limit]]


# Bounds for the "did you mean" suggestion below. It runs only on a
# catalog search that found nothing, but a synced catalog may hold
# 100,000 hostile records, so every input to it is capped before
# any distance is measured: records examined, distinct candidate
# words kept, words taken from one record, query tokens, and the
# length of a token or word that may be compared at all. Past a
# bound the suggestion simply sees less of the shelf -- it never
# scans a book's text, and it never keeps a page waiting.
MAX_SUGGEST_RECORDS = 10_000
MAX_SUGGEST_WORDS = 20_000
MAX_SUGGEST_WORDS_PER_RECORD = 128
MAX_SUGGEST_TOKENS = 8
MIN_SUGGEST_LENGTH = 3
MAX_SUGGEST_LENGTH = 32
# Per record, the characters and tags a suggestion will read: a
# hostile record may carry a 2,000-character title and 64 long
# tags, and 10,000 of those must not become a scan of their own.
MAX_SUGGEST_TITLE_CHARS = 400
MAX_SUGGEST_AUTHOR_CHARS = 200
MAX_SUGGEST_TAGS = 16
MAX_SUGGEST_TAG_CHARS = 100


def _suggest_cutoff(token: str) -> int:
    """How far a word may sit from ``token`` and still be offered.

    One edit for a short word, where two edits is a different word
    as often as a typo; two for an ordinary word; three only for a
    long one, which carries enough letters to stay recognisable."""
    if len(token) <= 5:
        return 1
    if len(token) <= 9:
        return 2
    return 3


def _edit_distance(a: str, b: str, cutoff: int) -> int | None:
    """Edits between two folded words, or None past ``cutoff``.

    Insertion, deletion, substitution, and one swapped pair of
    neighbouring letters (``casmuror``) each cost one, the slips
    typing actually makes. The table is abandoned as soon as a
    whole row sits past the cutoff, so a distant candidate costs
    a few cells, never its full rectangle."""
    if abs(len(a) - len(b)) > cutoff:
        return None
    previous: list[int] | None = None
    row = list(range(len(b) + 1))
    for i, char_a in enumerate(a, 1):
        before, row = row, [i] + [0] * len(b)
        for j, char_b in enumerate(b, 1):
            best = min(before[j] + 1, row[j - 1] + 1,
                       before[j - 1] + (char_a != char_b))
            if (previous is not None and i > 1 and j > 1
                    and char_a == b[j - 2] and a[i - 2] == char_b):
                best = min(best, previous[j - 2] + 1)
            row[j] = best
        previous = before
        if min(row) > cutoff:
            return None
    return row[-1] if row[-1] <= cutoff else None


def _token_answers(token: str, parts: _RecordParts) -> bool:
    """Whether one record answers ``token`` exactly as the search
    above would: a word start in a weighted field, or a whole
    shelf-wide tag or license word. A token some record answers is
    spelled as this shelf spells it, so it is never corrected."""
    forms = _token_forms(token)
    return (any(_match_kind_forms(forms, text) for _, text in parts.fields)
            or f" {token} " in parts.whole_tag_words
            or f" {token} " in parts.license_words
            or any(f" {form} " in parts.whole_tag_words
                   or f" {form} " in parts.license_words
                   for form, word_start in forms if not word_start))


def suggest_query(
    records: list[CatalogRecord],
    query: str,
    filters: SearchFilters | None = None,
    held_work_ids: frozenset[str] | None = None,
) -> str | None:
    """The query this shelf's own words suggest, or None.

    Measured by the hidden clients: ``casmuro`` found nothing and
    said nothing, one letter from a book on the shelf. When a
    catalog search finds nothing, each query token no examined
    record answers may be replaced by the nearest real word of a
    title, an author, or a tag as shown on this shelf -- accent-
    insensitive, the same folding the search uses, shown in the
    spelling the record carries (``Casmurro``, ``Póstumas``).
    Nothing is invented: a token with no word within its cutoff,
    a combination the corrected words still do not meet in one
    record, or words that all exist but never together each mean
    no suggestion at all, and the suggestion is run through
    :func:`search_records` before it is returned, so the link a
    reader clicks is never a second empty shelf. Filters narrow
    the pool first, so a suggestion never points past them;
    ``held_work_ids`` answers ``held_only`` the way the node does,
    from chunks actually held. The search itself is untouched --
    still no stemming, still exact word starts -- and this only
    offers; nothing is searched until the reader clicks.

    Deterministic: nearest first, then the longest shared start,
    then the word more records carry, then the folded word itself.
    Bounded as the constants above say; a catalog past the bounds
    is suggested from the part examined, in the order given.
    Full-text search gets no suggestion here: proving one inside
    the books would mean scanning them again, and an unproved
    suggestion is exactly what this refuses to make.
    """
    tokens = _tokens(query)
    if not tokens or len(tokens) > MAX_SUGGEST_TOKENS:
        return None
    if filters is not None and filters.held_only \
            and held_work_ids is not None:
        filters = _replace(filters, held_work_ids=held_work_ids)
    pool = []
    for record in records:
        if filters is not None and not filters.matches(record):
            continue
        pool.append(record)
        if len(pool) >= MAX_SUGGEST_RECORDS:
            break
    if not pool:
        return None
    parts = [_record_parts(record) for record in pool]
    missing = [token for token in dict.fromkeys(tokens)
               if not any(_token_answers(token, part) for part in parts)]
    if not missing:
        # Every word exists here; they just never meet. Correcting
        # a correctly spelled word would be inventing a typo.
        return None
    if any(not MIN_SUGGEST_LENGTH <= len(token) <= MAX_SUGGEST_LENGTH
           or not any(c.isalpha() for c in token)
           for token in missing):
        return None
    # Real words only, as the records state them: titles, authors,
    # and tags in the words the reader shows (LIV's own tags in
    # their Portuguese, never the hidden signed code). Counted by
    # records carrying the word, so one hostile record repeating a
    # word cannot outvote the shelf.
    shown: dict[str, str] = {}
    carried: dict[str, int] = {}
    for record in pool:
        here: dict[str, str] = {}
        texts = [(record.title or "")[:MAX_SUGGEST_TITLE_CHARS],
                 (record.author or "")[:MAX_SUGGEST_AUTHOR_CHARS]]
        texts += [(own_tag_display(tag) or tag)[:MAX_SUGGEST_TAG_CHARS]
                  for tag in record.tags[:MAX_SUGGEST_TAGS]]
        for text in texts:
            for word in _TOKEN.findall(text or ""):
                folded = _fold(word)
                if (MIN_SUGGEST_LENGTH <= len(folded)
                        <= MAX_SUGGEST_LENGTH
                        and any(c.isalpha() for c in folded)
                        and folded not in here):
                    here[folded] = word
                if len(here) >= MAX_SUGGEST_WORDS_PER_RECORD:
                    break
            if len(here) >= MAX_SUGGEST_WORDS_PER_RECORD:
                break
        for folded, word in here.items():
            if folded not in shown:
                if len(shown) >= MAX_SUGGEST_WORDS:
                    continue
                shown[folded] = word
            carried[folded] = carried.get(folded, 0) + 1
        if len(shown) >= MAX_SUGGEST_WORDS:
            break
    corrected = {}
    for token in missing:
        cutoff = _suggest_cutoff(token)
        best = None
        for folded in shown:
            distance = _edit_distance(token, folded, cutoff)
            if distance is None or distance == 0:
                continue
            start = 0
            for a, b in zip(token, folded):
                if a != b:
                    break
                start += 1
            rank = (distance, -start, -carried[folded], folded)
            if best is None or rank < best[0]:
                best = (rank, folded)
        if best is None:
            return None
        corrected[token] = shown[best[1]]
    suggestion = " ".join(corrected.get(token, token)
                           for token in tokens)
    if not search_records(pool, suggestion, limit=1):
        return None
    return suggestion


# Bounds for the named partial result below. It runs only on a
# catalog search that found nothing, but the query and the catalog
# are both someone else's to size: distinct words and records
# examined are capped before any record is read, so two hundred
# typed terms cost a tokenising and a refusal, never a combinatorial
# walk of subsets (there is no such walk at any size -- see
# partial_search). Past the records bound the partial is chosen
# from the part examined, in the order given, and the chosen words
# are then searched over the whole catalog, so the count a reader
# sees is the shelf's, never the examined part's.
MAX_PARTIAL_TOKENS = 12
MAX_PARTIAL_RECORDS = 10_000
# Words that carry no book by themselves: articles, prepositions,
# and conjunctions of the languages this shelf is read in, folded.
# Deliberately only function words -- "como", "mais", "livro", and
# "romance" are real title words here and stay significant. A
# partial must keep at least one word outside this set, so dropping
# everything but "de" can never dress the whole shelf up as an
# answer.
_PARTIAL_STOPWORDS = frozenset(
    "a o as os um uma uns umas de do da dos das em no na nos nas "
    "ao aos pelo pela pelos pelas por para com sem e ou que se "
    "the an of in on at to for by and or with from "
    "el la los las un del y en il le les des du et".split())


def _significant(token: str) -> bool:
    """Whether a word can carry a partial result by itself: not a
    function word, and more than one letter -- a year or a bare
    number ("1899", the "3" of ``3º``) counts, a lone initial or
    article does not."""
    return (token not in _PARTIAL_STOPWORDS
            and (len(token) >= 2 or token.isdigit()))


class PartialSearch(NamedTuple):
    """The closest honest answer to a search that found nothing:
    the words kept and the words dropped, each as the reader typed
    it, the kept words as a query that can be linked, and every
    record that query really finds under the same filters."""

    kept: tuple[str, ...]
    dropped: tuple[str, ...]
    query: str
    records: list


def partial_search(
    records: list[CatalogRecord],
    query: str,
    filters: SearchFilters | None = None,
    held_work_ids: frozenset[str] | None = None,
) -> PartialSearch | None:
    """The best named partial for an empty catalog search, or None.

    Measured by the hidden clients on the exact published 0.32.0:
    the catalog is a strict AND, so ``livro dom casmurro``,
    ``machado casmurro capitu``, ``cortiço machado`` (the author
    misremembered), and ``sonetos portugueses`` each found nothing
    and said nothing partial -- with the empty page still pointing
    at new books and the network, as if a book on the shelf were
    missing. A reader who remembers too much is the ordinary case,
    not an error. When a search of two or more distinct words finds
    nothing, this names the words that have to go and hands back
    what the rest really find, under these same filters; the caller
    says plainly that it is not the search that was asked for.

    No subsets are enumerated. One pass reads which of the typed
    words each examined record answers, exactly as the search
    matches them (:func:`_token_answers`), and a record's own
    answered set is the most any partial through that record could
    keep -- so the candidates are those sets, at most one per
    record, and two hundred terms are refused at the token bound
    before even that. The winner keeps the most significant words
    (function words never outvote a title word), then the most
    words altogether, then -- among equals -- the one finding the
    fewest works, because the specific word is the useful one
    (``cortiço`` alone is one book, ``machado`` alone is nine), and
    a last tie keeps the words typed first. Every step is a
    function of the query and the shelf, never of catalog order.

    Nothing is dressed up: a search that finds something, one word
    alone, words no record answers at all, and a partial that
    would keep only function words (``de xyz``) each return None,
    and the kept words are run through :func:`search_records` over
    the whole catalog before they are returned, so what is shown
    is what that search really finds. The search itself is
    untouched -- still a strict AND -- and full-text search gets
    no partial here: proving one inside the books would mean
    scanning them again per dropped word.
    """
    tokens = list(dict.fromkeys(_tokens(query)))
    if not 2 <= len(tokens) <= MAX_PARTIAL_TOKENS:
        return None
    if filters is not None and filters.held_only \
            and held_work_ids is not None:
        filters = _replace(filters, held_work_ids=held_work_ids)
    pool = []
    for record in records:
        if filters is not None and not filters.matches(record):
            continue
        pool.append(record)
        if len(pool) >= MAX_PARTIAL_RECORDS:
            break
    if not pool:
        return None
    significant = sum(1 << index for index, token in enumerate(tokens)
                      if _significant(token))
    full = (1 << len(tokens)) - 1
    # Which typed words each distinct answered set holds, and the
    # works answering exactly that set: at most 2**12 sets however
    # large the catalog, so counting a candidate's works walks
    # sets, never records times candidates.
    works_by_mask: dict[int, set[str]] = {}
    for record in pool:
        parts = _record_parts(record)
        mask = sum(1 << index for index, token in enumerate(tokens)
                   if _token_answers(token, parts))
        if mask == full:
            return None  # the search itself already answered
        if mask:
            works_by_mask.setdefault(mask, set()).add(record.work_id)
    candidates = [mask for mask in works_by_mask if mask & significant]
    if not candidates:
        return None
    best_kept = max(((mask & significant).bit_count(),
                     mask.bit_count()) for mask in candidates)
    candidates = [mask for mask in candidates
                  if ((mask & significant).bit_count(),
                      mask.bit_count()) == best_kept]

    def rank(mask: int):
        works: set[str] = set()
        for answered, held in works_by_mask.items():
            if answered & mask == mask:
                works |= held
        return (len(works),
                tuple(index for index in range(len(tokens))
                      if mask >> index & 1))

    winner = min(candidates, key=rank)
    typed: dict[str, str] = {}
    for word in _TOKEN.findall(query):
        for token in _tokens(word):
            typed.setdefault(token, word)
    kept = tuple(typed.get(tokens[index], tokens[index])
                 for index in range(len(tokens)) if winner >> index & 1)
    dropped = tuple(typed.get(tokens[index], tokens[index])
                    for index in range(len(tokens))
                    if not winner >> index & 1)
    kept_query = " ".join(kept)
    found = search_records(records, kept_query,
                           limit=max(1, len(records)), filters=filters)
    if not found:
        return None
    # One significant word kept, another significant word dropped,
    # and the kept word answers only through a tag: that is a
    # subject a book is filed under, not the book the reader named.
    # Measured on the exact published 0.42.36 (hidden clients,
    # common): "Guerra e Paz" -- Tolstoy, not on the shelf -- was
    # answered with Iaiá Garcia as "the closest this shelf has",
    # because that record carries the tag "Guerra do Paraguai";
    # the reader asked for a title and was handed an unrelated
    # novel for a reason no card face shows. A kept word that
    # answers in a title, an author, or the code field (a year, a
    # language, a format -- all printed on the card) still carries
    # a partial by itself, exactly as before; a tag-only word does
    # not, and the honest answer is no partial at all.
    kept_significant = [token for index, token in enumerate(tokens)
                        if winner >> index & 1 and _significant(token)]
    dropped_significant = [
        word for word in dropped
        if any(_significant(token) for token in _tokens(word))]
    if len(kept_significant) == 1 and dropped_significant:
        token = kept_significant[0]
        forms = _token_forms(token)
        if not any(
                _match_kind_forms(forms, text)
                for record in found
                for weight, text in _record_parts(record).fields
                if weight != 2):
            return None
    return PartialSearch(kept, dropped, kept_query, found)
