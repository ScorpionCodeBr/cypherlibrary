"""The reading showing, kept so a book opens fast the second time.

Opening a book rebuilds its whole showing -- the stylesheet cascade
per element, emphasis, layout, images, internal links -- and on the
bundled classics that measured roughly three to five seconds of CPU,
every single time, in silence. The showing is a pure function of the
verified bytes, the reader's language, the first record's title and
author (the book index skips headings that merely repeat them), and
the renderer version that made it, so it can be kept instead of
rebuilt: ``render_cache.json`` beside the node's state, keyed by the
work ID (the content hash) plus those inputs.

The cache is derived data only, with the same posture as the
full-text index (``fulltext.py``): never signed, synced, gossiped, or
bundled; deleting it loses nothing but speed; a work that leaves the
shelf has its showing dropped with it, never kept as a shadow copy.
The reader consults it only after ``get_work`` has re-verified every
chunk hash, so tampered bytes are refused before any cached showing
could be served, and the work ID in the key names exactly the bytes
that verified.

A cached showing is markup this shelf will put on a page, so entries
are authenticated, not merely well-shaped: each persisted entry
carries an HMAC under a random local key (``render_cache.key``,
owner-only, never backed up or bundled with the cache). Without the
MAC, a planted or copied cache file could put invented markup on the
reading page of a verified book. An entry whose MAC does not verify,
whose shape is wrong, or that was rendered by another renderer
version is dropped and the book rendered again; a corrupt or
oversized file loads as an empty cache, never a crash. Honest limit,
the index's own: whoever can read the whole shelf directory can read
the key and forge entries, as they can replace any state file; the
MAC stops a cache that arrives without this shelf's key -- a copied
or restored shelf, a handed-over starter -- from speaking for books
it never rendered. The reading page's no-script policy stands either
way.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import stat
import tempfile
import threading
from pathlib import Path

from .statefile import read_state_json
from .work import is_valid_work_id

CACHE_FILENAME = "render_cache.json"
CACHE_KEY_FILENAME = "render_cache.key"
CACHE_FORMAT = "cypherlibrary-render-cache/1"
# The showing's own version, deliberately not the software's:
# showings used to be stamped with the release number, so every
# patch -- however unrelated to reading -- discarded every kept
# showing and charged the first opening of every book again.
# Bump this only when the showing itself changes (the EPUB/PDF
# bodies in ``reader.py``, the extractors they call, the display
# budgets that cut it, or a string those bodies put on the page),
# and clear the legacy stamps
# below in the same change: they name this renderer and no other.
# renderer/2: a book link lands on the block its fragment names
# (or reads as words only), the index carries the chapter
# numeral the body states and a way to ask for a chapter, and
# the reading note says so -- so a showing kept by renderer/1,
# wrong links and all, is rebuilt and never served again. The
# preparation page already says a book can be prepared again
# when the way books are shown changes; this is that change.
# renderer/3: the kept showing is the whole book, split into
# capped reading parts when served, instead of the first million
# characters with the ending cut off -- a showing kept by
# renderer/2 would serve that cut book forever, so it is rebuilt.
# renderer/4: a chapter that opens a spine file keeps its heading
# -- in the reading of a source edition, whose chunk titles are
# never printed, and in the index of every book -- instead of
# vanishing with the file title it became, and the index anchors
# renumber around the chapters that came back; a showing kept by
# renderer/3 would serve the missing chapters forever.
# renderer/5: the book index itself names a repeated chapter
# with the section above it ("VOLUME II - III"), the same naming
# as the selector and the saved place; a showing kept by
# renderer/4 would serve bare, indistinguishable numerals in
# the index forever, so it is rebuilt. Anchors never move.
# renderer/6: a block container is a block, so a poem set as
# containers of line containers reads one verse per line with its
# stanzas apart, never one glued wall; a showing kept by
# renderer/5 would serve that wall forever, so it is rebuilt.
# renderer/7: the book's headings stand at consecutive levels
# under the page (a chapter an edition set in h4/h5 no longer
# reads as h6 under an h3 title page, so heading navigation in
# a screen reader skips nothing), and the technical extraction
# note is folded instead of standing before the book; a showing
# kept by renderer/6 would serve the flattened headings forever,
# so it is rebuilt. Anchors never move.
# renderer/8: EPUB chapters are bounded by element caps (a hostile
# chapter cached before the cap must not keep its old showing) and
# the book index carries the reading-contents class that keeps
# LIV's own chrome out of the searchable text (a showing kept by
# renderer/7 would count LIV's words as the book's forever), so
# it is rebuilt once; the cost is one re-render per book read.
# Anchors never move.
# renderer/9: a chapter extraction could not read is named in the
# reader's language ("Capítulo 2", not the extractor's English
# fallback) in the contents and the reading; a showing kept by
# renderer/8 would serve the English name forever.
# renderer/10: a play whose edition sets every speaker's cue as
# a heading is indexed by its acts and scenes instead of its
# speeches (688 entries for one comedy), and a repeated scene
# is named by its act; a showing kept by renderer/9 would serve
# the speech-per-chapter index forever. The reading's blocks
# and every kept entry's anchor are unchanged.
# renderer/11: a PDF's reading note no longer promises images
# "shown where the page paints them" when none could be shown,
# and names the paintings left out; a showing kept by
# renderer/10 would keep the false promise forever.
# renderer/12: an EPUB whose headings earn no index carries
# generated reading places (ponto-N anchors, the same shape a
# text's places have) through the text, so its kept entries are
# no longer only chapter anchors; a showing kept by
# renderer/11 has no places in it and would serve a book that
# cannot be marked anywhere forever, so it is rebuilt once.
RENDERER_VERSION = "renderer/12"
# Releases that rendered this identical showing and stamped it
# with the software version instead. None did: 0.4.4-0.4.6
# rendered renderer/1, and their entries must not load here.
_LEGACY_RENDERER_STAMPS = frozenset()
KINDS = ("epub", "pdf")
# A showing is most of a book as markup, so the cache gets its own
# small budget: the books actually being read, not the whole shelf
# twice. Oldest entries are evicted first; one showing larger than
# the per-entry cap is rendered every time and never kept.
MAX_ENTRIES = 24
MAX_SCANNED_ENTRIES = 10_000
MAX_ENTRY_CHARS = 24_000_000
MAX_TOTAL_CHARS = 48_000_000
MAX_CACHE_FILE_BYTES = 192 * 1024 * 1024
MAX_INDEX_ENTRIES = 5_000
MAX_HEADING_CHARS = 1_000
MAX_TOTAL_BOOK_CHARS = 20_000_000

_FIELDS = frozenset({"work_id", "kind", "lang", "context", "version",
                     "html", "entries", "total", "mac"})
_LANG = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*")
_CONTEXT = re.compile(r"[0-9a-f]{64}|")
_ANCHOR = re.compile(r"titulo-[0-9]{1,6}|ponto-[0-9]{1,6}")


def context_digest(title: str, author: str) -> str:
    """The record inputs a showing depends on, as one digest."""
    return hashlib.sha256(json.dumps(
        [title, author], ensure_ascii=False,
        separators=(",", ":")).encode("utf-8")).hexdigest()


def _sane_entries(raw: object) -> list[tuple[str, str, int]] | None:
    if not isinstance(raw, list) or len(raw) > MAX_INDEX_ENTRIES:
        return None
    entries = []
    for item in raw:
        if not isinstance(item, list) or len(item) != 3:
            return None
        anchor, heading, offset = item
        if (not isinstance(anchor, str)
                or not _ANCHOR.fullmatch(anchor)
                or not isinstance(heading, str)
                or len(heading) > MAX_HEADING_CHARS
                or not isinstance(offset, int)
                or isinstance(offset, bool)
                or not 0 <= offset <= MAX_TOTAL_BOOK_CHARS):
            return None
        entries.append((anchor, heading, offset))
    return entries


def _entry_mac(key: bytes, work_id: str, kind: str, lang: str,
               context: str, version: str, html: str,
               entries: list[tuple[str, str, int]],
               total: int) -> str:
    canonical = json.dumps(
        [CACHE_FORMAT, work_id, kind, lang, context, version, html,
         [list(entry) for entry in entries], total],
        ensure_ascii=False, separators=(",", ":"),
    ).encode("utf-8")
    return hmac.new(key, canonical, hashlib.sha256).hexdigest()


class RenderCache:
    """Rendered reading showings for held works, beside the node.

    Keyed by ``(work_id, kind, lang, context)``; the renderer
    version is stored per entry and only this renderer's showings
    are ever loaded or served, so a changed showing re-renders
    rather than serving what an older renderer made, while an
    unrelated software update keeps every book opening right
    away. In memory when the node is.
    """

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else None
        # Insertion order is eviction order (oldest first); a hit
        # moves its entry to the newest end, so the book being read
        # is the last one evicted.
        self.entries: dict[tuple, tuple] = {}
        self._dirty = False
        self._lock = threading.RLock()
        # Saves are serialized whole: a showing being written while
        # its book is removed must never land after the removal's
        # own save and put the shadow copy back on disk.
        self._save_lock = threading.Lock()
        self._generation = 0
        self._key: bytes | None = None
        if self.path:
            self._load()

    def __len__(self) -> int:
        with self._lock:
            return len(self.entries)

    @property
    def total_chars(self) -> int:
        with self._lock:
            return sum(len(html)
                       for html, _, _ in self.entries.values())

    def _file(self) -> Path:
        assert self.path is not None
        return self.path / CACHE_FILENAME

    def _key_file(self) -> Path:
        assert self.path is not None
        return self.path / CACHE_KEY_FILENAME

    def _read_key(self) -> bytes | None:
        """This shelf's cache key, or None when there is no usable
        one (absent, a symlink or non-regular file, oversized, or
        not 32 bytes of hex) -- the index key's rules, for the same
        reason: a planted link must not choose the key a cache is
        verified under."""
        try:
            info = self._key_file().lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size > 4096:
                return None
            descriptor = os.open(
                self._key_file(),
                os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                | getattr(os, "O_NONBLOCK", 0))
            try:
                opened = os.fstat(descriptor)
                if not stat.S_ISREG(opened.st_mode) or \
                        opened.st_size > 4096:
                    return None
                with os.fdopen(descriptor, "rb") as handle:
                    descriptor = -1
                    raw = handle.read(4097)
            finally:
                if descriptor >= 0:
                    os.close(descriptor)
        except OSError:
            return None
        try:
            key = bytes.fromhex(raw.decode("ascii").strip())
        except (UnicodeDecodeError, ValueError):
            return None
        return key if len(key) == 32 else None

    def _ensure_key(self) -> bytes:
        """The cache key, minting and publishing one if needed, by
        hard link from an exclusively created 0600 temporary file
        so nothing existing is ever replaced (see ``fulltext.py``)."""
        if self._key is not None:
            return self._key
        assert self.path is not None
        self.path.mkdir(parents=True, exist_ok=True)
        existing = self._read_key()
        if existing is not None:
            self._key = existing
            return existing
        key = secrets.token_bytes(32)
        handle, tmp = tempfile.mkstemp(
            dir=self.path, prefix=".render-cache-key-", suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="ascii") as stream:
                stream.write(key.hex() + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(tmp, self._key_file())
            except FileExistsError:
                raced = self._read_key()
                if raced is not None:
                    key = raced
            except OSError:
                pass  # cannot publish: this run's key still signs
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        self._key = key
        return key

    def _load(self) -> None:
        self._key = self._read_key()
        if self._key is None:
            # No key this shelf minted: nothing in a cache file can
            # be authenticated, so nothing in it is trusted.
            return
        try:
            data = read_state_json(self._file(), MAX_CACHE_FILE_BYTES)
        except (OSError, ValueError):
            return  # absent, oversized, corrupt: render again
        if not isinstance(data, dict) \
                or data.get("format") != CACHE_FORMAT:
            return
        raw_entries = data.get("entries")
        if not isinstance(raw_entries, list):
            return
        total_chars = 0
        for item in raw_entries[:MAX_SCANNED_ENTRIES]:
            if len(self.entries) >= MAX_ENTRIES:
                break
            if not isinstance(item, dict) or set(item) != _FIELDS:
                continue
            work_id, kind = item.get("work_id"), item.get("kind")
            lang, context = item.get("lang"), item.get("context")
            version, html = item.get("version"), item.get("html")
            total = item.get("total")
            if (not is_valid_work_id(work_id) or kind not in KINDS
                    or not isinstance(lang, str)
                    or not _LANG.fullmatch(lang)
                    or not isinstance(context, str)
                    or not _CONTEXT.fullmatch(context)
                    # Another renderer's showing is never served:
                    # the showing may have changed under it. The
                    # legacy stamps are this same renderer, named
                    # by the release that happened to make it.
                    or not isinstance(version, str)
                    or (version != RENDERER_VERSION
                        and version not in _LEGACY_RENDERER_STAMPS)
                    or not isinstance(html, str)
                    or not html or len(html) > MAX_ENTRY_CHARS
                    or not isinstance(total, int)
                    or isinstance(total, bool)
                    or not 0 <= total <= MAX_TOTAL_BOOK_CHARS):
                continue
            key = (work_id, kind, lang, context)
            if key in self.entries:
                continue
            entries = _sane_entries(item.get("entries"))
            if entries is None:
                continue
            mac = item.get("mac")
            try:
                proven = _entry_mac(
                    self._key, work_id, kind, lang, context,
                    version, html, entries, total)
            except UnicodeEncodeError:
                # A lone surrogate is valid JSON and no showing this
                # shelf rendered: drop the entry, never the shelf.
                continue
            if not isinstance(mac, str) or not hmac.compare_digest(
                    mac.encode("utf-8", "surrogatepass"),
                    proven.encode("ascii")):
                # Planted or edited: this markup is not proven to be
                # a showing this shelf rendered from that book.
                continue
            if total_chars + len(html) > MAX_TOTAL_CHARS:
                continue
            total_chars += len(html)
            self.entries[key] = (html, entries, total)

    def get(self, work_id: str, kind: str, lang: str,
            context: str) -> tuple | None:
        with self._lock:
            key = (work_id, kind, lang, context)
            entry = self.entries.pop(key, None)
            if entry is None:
                return None
            self.entries[key] = entry  # newest: evicted last
            html, entries, total = entry
            return html, list(entries), total

    def put(self, work_id: str, kind: str, lang: str, context: str,
            html: str, entries: list, total: int) -> None:
        """Keep one showing, evicting oldest entries to stay inside
        the budgets. Anything out of shape is simply not kept; the
        book renders again next time."""
        sane = _sane_entries([list(entry) for entry in entries])
        if (not is_valid_work_id(work_id) or kind not in KINDS
                or not _LANG.fullmatch(lang or "")
                or not _CONTEXT.fullmatch(context or "")
                or not html or len(html) > MAX_ENTRY_CHARS
                or sane is None
                or not isinstance(total, int)
                or isinstance(total, bool)
                or not 0 <= total <= MAX_TOTAL_BOOK_CHARS):
            return
        with self._lock:
            key = (work_id, kind, lang, context)
            self.entries.pop(key, None)
            self.entries[key] = (html, sane, total)
            while len(self.entries) > MAX_ENTRIES or \
                    self.total_chars > MAX_TOTAL_CHARS:
                oldest = next(iter(self.entries))
                if oldest == key:
                    break
                del self.entries[oldest]
            self._dirty = True
            self._generation += 1

    def discard(self, work_id: str) -> None:
        with self._lock:
            stale = [key for key in self.entries if key[0] == work_id]
            for key in stale:
                del self.entries[key]
            if stale:
                self._dirty = True
                self._generation += 1

    def retain(self, held_work_ids: set[str]) -> None:
        """Drop showings for works no longer held: a showing must
        not outlive the copy it was rendered from."""
        with self._lock:
            stale = [key for key in self.entries
                     if key[0] not in held_work_ids]
            for key in stale:
                del self.entries[key]
            if stale:
                self._dirty = True
                self._generation += 1

    def save_if_dirty(self) -> None:
        with self._save_lock:
            self._save_if_dirty()

    def _save_if_dirty(self) -> None:
        with self._lock:
            if not self.path or not self._dirty:
                return
            entries = dict(self.entries)
            generation = self._generation
        self.path.mkdir(parents=True, exist_ok=True)
        key = self._ensure_key() if entries else None
        payload = json.dumps({
            "format": CACHE_FORMAT,
            "entries": [
                {"work_id": work_id, "kind": kind, "lang": lang,
                 "context": context, "version": RENDERER_VERSION,
                 "html": html,
                 "entries": [list(entry) for entry in index],
                 "total": total,
                 "mac": _entry_mac(key, work_id, kind, lang, context,
                                   RENDERER_VERSION, html, index, total)}
                for (work_id, kind, lang, context), (html, index, total)
                in entries.items()
            ],
        }, ensure_ascii=False)
        # Write-then-replace through an exclusively created 0600
        # temporary file, like reading progress: which books someone
        # opens is private, a crash mid-save loses at most the
        # cache, and a planted symlink is replaced, never followed.
        handle, tmp = tempfile.mkstemp(
            dir=self.path, prefix=".render-cache-", suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, self._file())
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        with self._lock:
            if self._generation == generation:
                self._dirty = False
