"""The collection channel: how new public-domain books arrive.

The project lead says, in chat, "put this book in the software".
A curator then publishes the book in a signed catalog — one
static JSON file (``acervo.json``) beside the book files on the
site, or on any mirror of it. There is no account and no central
server of ours: the catalog is a signed file, and any copy of it
that verifies is as good as any other.

The installed software checks the catalog only when the reader
asks ("Verificar livros novos") or, if the opt-in network is on,
once per sync round — declared on the channel page, never
hidden. With the network off and no click, nothing is fetched.

Trust rules, in order:

1. The catalog's Ed25519 signature is verified against the
   curation public key pinned below before anything in it is
   believed. A tampered or unsigned catalog is refused whole.
2. Each book's bytes are checked against the sha256 and size in
   the signed catalog before shelving. Different bytes are
   refused, never signed over.
3. Downloading is one explicit confirmation by default. The
   reader may opt in to automatic download of catalog classics
   while the network is on; the default is to ask.

The signature proves the catalog came from the curation key; it
does not prove a book is good, and the hash proves exact bytes,
not quality. Curation (public domain, life-plus-70, free
edition/translation, provenance) is recorded per book in
``cypherlibrary/classics.py`` and ``docs/CLASSICS.md``.
"""

from __future__ import annotations

import hashlib
import json
import threading
import urllib.request
from dataclasses import dataclass

from .formatcheck import non_book_kind
from .identity import Identity, verify_signature

CHANNEL_FORMAT = "cypherlibrary-collection-channel/1"
DEFAULT_CHANNEL_URL = (
    "https://scorpioncodebr.github.io/cypherlibrary/acervo.json")
# Curation public key pinned in the software. The private half
# lives outside every repository, with the project lead; rotating
# it means shipping a new pin in a new version, stated plainly.
CURATION_PUBLIC_KEY_HEX = (
    "bd91bf7fa43842553abfabbb48a6575840bd5b2b5af0126689112b1be1c055b5")
MAX_CATALOG_BYTES = 2 * 1024 * 1024
MAX_BOOK_BYTES = 64 * 1024 * 1024


class ChannelError(ValueError):
    """A plain-language refusal: nothing was trusted or shelved."""


@dataclass(frozen=True)
class ChannelBook:
    title: str
    author: str
    year: int
    language: str
    format: str
    size: int
    sha256: str
    edition: str
    license: str
    provenance: str
    file: str  # path relative to the catalog's address


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def build_catalog(books: list[dict], identity: Identity,
                  published_at: int) -> dict:
    """A signed catalog document from book rows (see site build)."""
    payload = {
        "format": CHANNEL_FORMAT,
        "published_at": published_at,
        "books": books,
    }
    signature = identity.sign(_canonical(payload))
    return {
        **payload,
        "curator": identity.public_key_hex,
        "signature": signature.hex(),
    }


def _book_from_row(row: object) -> ChannelBook:
    """One catalog row, validated exactly as the signed catalog
    validates it. Shared by :func:`parse_catalog` and the
    persisted channel state, so a list read back from disk is
    held to the same shape as a list just verified."""
    if not isinstance(row, dict):
        raise ChannelError("a catalog row is malformed; "
                           "refusing the catalog")
    try:
        book = ChannelBook(
            title=str(row["title"]), author=str(row["author"]),
            year=int(row["year"]),
            language=str(row["language"]),
            format=str(row["format"]), size=int(row["size"]),
            sha256=str(row["sha256"]),
            edition=str(row["edition"]),
            license=str(row["license"]),
            provenance=str(row["provenance"]),
            file=str(row["file"]))
    except (KeyError, TypeError, ValueError) as error:
        raise ChannelError(
            "a catalog row is missing fields; refusing the "
            "catalog") from error
    if non_book_kind(book.format):
        # This catalog promises books, and automatic download
        # may fetch from it with no click: a row declaring a
        # program, an archive, or no book format at all refuses
        # the catalog whole, like any other row that does not
        # check out.
        raise ChannelError(
            "a catalog row is not a known book format; "
            "refusing the catalog")
    if (not book.title or book.size <= 0
            or book.size > MAX_BOOK_BYTES
            or len(book.sha256) != 64
            or book.file.startswith("/")
            or ".." in book.file.split("/")):
        raise ChannelError(
            "a catalog row does not check out; refusing the "
            "catalog")
    return book


def _book_row(book: ChannelBook) -> dict:
    return {
        "title": book.title, "author": book.author,
        "year": book.year, "language": book.language,
        "format": book.format, "size": book.size,
        "sha256": book.sha256, "edition": book.edition,
        "license": book.license, "provenance": book.provenance,
        "file": book.file,
    }


# -- the last verified list, kept on the shelf -------------------
#
# A checked list used to live only in the reader process: closing
# and reopening LIV emptied the channel page back to its starting
# state, and the reader had to check again to see the books they
# had already been shown (hidden clients on 0.42.19, confirmed by
# two personas). The verified list is therefore kept beside the
# shelf in ``channel.json`` and read back at startup. It is the
# shelf's own copy of a catalog whose signature was verified when
# it was fetched — loading it re-validates every row's shape but
# does not (and cannot) re-verify the signature, so it carries
# exactly the trust of the shelf's other state files: whoever can
# rewrite the shelf directory can rewrite this list, and even a
# rewritten list cannot shelve wrong bytes, because a download
# still has to match the row's signed size and sha256 before
# anything is signed over it. Losing the file loses only the
# list; checking again rebuilds it. A backup does not carry it,
# like the other derived files.
CHANNEL_STATE_FORMAT = "cypherlibrary-channel-state/1"
CHANNEL_STATE_FILENAME = "channel.json"


def save_channel_state(path, books: list[ChannelBook],
                       url: str = DEFAULT_CHANNEL_URL) -> None:
    """Keep the last verified list beside the shelf (no-op for an
    in-memory shelf). Written through the shared state writer:
    bounded, atomic, never through a planted symlink."""
    if path is None:
        return
    from pathlib import Path

    from .statefile import write_state_text
    payload = {
        "format": CHANNEL_STATE_FORMAT,
        "url": str(url),
        "books": [_book_row(book) for book in books],
    }
    write_state_text(
        Path(path) / CHANNEL_STATE_FILENAME,
        json.dumps(payload, ensure_ascii=False, sort_keys=True))


def load_channel_state(path) -> tuple[list[ChannelBook], str] | None:
    """The kept list and the address it came from, or ``None``.

    Absent, unreadable, oversized, wrongly shaped, or holding a
    row the signed catalog itself would refuse: ``None`` — the
    channel page starts empty, as a new shelf does, and no book
    is ever invented from a damaged file."""
    if path is None:
        return None
    from pathlib import Path

    from .statefile import read_state_json
    try:
        data = read_state_json(Path(path) / CHANNEL_STATE_FILENAME,
                               MAX_CATALOG_BYTES)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) \
            or data.get("format") != CHANNEL_STATE_FORMAT:
        return None
    rows = data.get("books")
    if not isinstance(rows, list):
        return None
    try:
        books = [_book_from_row(row) for row in rows]
    except ChannelError:
        return None
    url = data.get("url")
    if not isinstance(url, str) or not url:
        url = DEFAULT_CHANNEL_URL
    return books, url


def parse_catalog(raw: bytes,
                  public_key_hex: str = CURATION_PUBLIC_KEY_HEX,
                  ) -> list[ChannelBook]:
    """Verify the signature first; only then read the books.

    Raises ChannelError on anything malformed, unsigned, signed
    by another key, or tampered — the whole catalog is refused,
    never partially trusted.
    """
    if len(raw) > MAX_CATALOG_BYTES:
        raise ChannelError("catalog is too large; refusing it")
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ChannelError(
            "the catalog is not readable JSON; refusing it"
        ) from error
    if not isinstance(doc, dict) \
            or doc.get("format") != CHANNEL_FORMAT:
        raise ChannelError(
            "this is not a LIV collection catalog; refusing it")
    if doc.get("curator") != public_key_hex:
        raise ChannelError(
            "the catalog was not signed by the curation key this "
            "software trusts; refusing it")
    payload = {
        "format": doc["format"],
        "published_at": doc.get("published_at"),
        "books": doc.get("books"),
    }
    try:
        signature = bytes.fromhex(str(doc.get("signature", "")))
    except ValueError:
        signature = b""
    if not verify_signature(public_key_hex, _canonical(payload),
                            signature):
        raise ChannelError(
            "the catalog signature does not check out — it may "
            "have been tampered with; refusing it whole, "
            "nothing was downloaded")
    rows = doc.get("books")
    if not isinstance(rows, list):
        raise ChannelError("the catalog lists no books; refusing it")
    return [_book_from_row(row) for row in rows]


def new_books(node, books: list[ChannelBook]) -> list[ChannelBook]:
    """Catalog books this shelf does not hold yet (by exact bytes
    where known, else by title+author already shelved)."""
    held_titles = {
        (r.title.strip().lower(), r.author.strip().lower())
        for r in node.records.values()
        if node.has_work(r.work_id)}
    # A book the reader removed is never "new" again: not by its
    # exact bytes, and not as another edition of the same
    # title+author. With automatic download on, offering it here
    # would fetch it back with no click at all.
    removed_titles = {
        (r.title.strip().lower(), r.author.strip().lower())
        for r in node.records.values()
        if r.work_id in node.declined}
    return [b for b in books
            if f"cl1-{b.sha256}" not in node.declined
            and (b.title.strip().lower(),
                 b.author.strip().lower()) not in held_titles
            and (b.title.strip().lower(),
                 b.author.strip().lower()) not in removed_titles]


def _fetch(url: str, max_bytes: int, timeout: float = 30.0) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "CypherLibrary channel check"})
    with urllib.request.urlopen(request, timeout=timeout) as reply:
        data = reply.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ChannelError("the download is larger than expected; "
                           "refusing it")
    return data


def check_channel(url: str = DEFAULT_CHANNEL_URL,
                  public_key_hex: str = CURATION_PUBLIC_KEY_HEX,
                  fetcher=None) -> list[ChannelBook]:
    """Fetch and verify the signed catalog; return its books."""
    fetch = fetcher or (lambda u: _fetch(u, MAX_CATALOG_BYTES))
    try:
        raw = fetch(url)
    except ChannelError:
        raise
    except Exception as error:
        # The raw error is never shown (hidden clients on
        # 0.42.4, hurried F1): a double click on the check
        # button answered with a raw SSL/urlopen string no
        # ordinary reader can act on. The plain sentence is
        # the whole message; the cause stays chained for
        # whoever debugs with a traceback.
        raise ChannelError(
            "could not reach the catalog; nothing was "
            "downloaded — check the connection and try again"
        ) from error
    return parse_catalog(raw, public_key_hex)


# One download per book at a time, across every caller in this
# process (the reader's click, the network's automatic download):
# a double click used to fetch the same large book twice and sign
# two catalog records for one work, leaving a permanent duplicate
# card on the shelf (hidden clients on 0.42.5, hurried). The
# second caller waits on the per-book lock, then sees the work
# already held and fetches nothing.
_download_locks: dict[str, threading.Lock] = {}
_download_locks_guard = threading.Lock()


def _download_lock(sha256: str) -> threading.Lock:
    with _download_locks_guard:
        lock = _download_locks.get(sha256)
        if lock is None:
            lock = _download_locks[sha256] = threading.Lock()
        return lock


def download_book(node, identity: Identity, book: ChannelBook,
                  catalog_url: str = DEFAULT_CHANNEL_URL,
                  fetcher=None) -> dict:
    """Download one catalog book, verify its hash, shelve it.

    The bytes must match the signed sha256/size exactly or the
    book is refused and nothing is signed. A book this shelf
    already holds is not downloaded or signed again: the report
    says ``already_held`` and the shelf keeps its one record.
    """
    with _download_lock(book.sha256):
        return _download_book_locked(node, identity, book,
                                     catalog_url, fetcher)


def _download_book_locked(node, identity: Identity,
                          book: ChannelBook,
                          catalog_url: str = DEFAULT_CHANNEL_URL,
                          fetcher=None) -> dict:
    work_id = f"cl1-{book.sha256}"
    if node.has_work(work_id):
        return {"title": book.title, "work_id": work_id,
                "size": book.size, "already_held": True}
    base = catalog_url.rsplit("/", 1)[0] + "/"
    url = base + book.file
    fetch = fetcher or (lambda u: _fetch(u, MAX_BOOK_BYTES))
    try:
        data = fetch(url)
    except ChannelError:
        raise
    except Exception as error:
        # Exactly the catalog check's sentence, word for word
        # (hidden clients on 0.42.5, tech): the check localised
        # it and the download answered in English, so a reader
        # whose channel failed at the download step met a
        # language that is not theirs. One failure, one plain
        # sentence, localised once in the reader's table. The
        # cause stays chained for whoever debugs.
        raise ChannelError(
            "could not reach the catalog; nothing was "
            "downloaded — check the connection and try again"
        ) from error
    if len(data) != book.size or \
            hashlib.sha256(data).hexdigest() != book.sha256:
        raise ChannelError(
            f"the downloaded copy of {book.title!r} does not "
            "match the signed hash in the catalog; refusing it, "
            "nothing was shelved")
    from .curated_tags import curated_tags
    record = node.add_work(
        data, identity, title=book.title, author=book.author,
        language=book.language, format=book.format,
        year=book.year or None, license=book.license,
        provenance=book.provenance,
        # The curated genre and subject are assigned here, on
        # this machine, from the same map the starter shelf
        # reads -- so a channel book downloaded from now on
        # arrives findable by "sertão" or "teatro" with no
        # catalog re-signed.  A title the map does not know, or
        # knows under another author, keeps the plain three:
        # never a guessed genre.
        tags=["classic", "public-domain", "collection-channel",
              *curated_tags(book.title, book.author)])
    return {"title": book.title, "work_id": record.work_id,
            "size": len(data)}
