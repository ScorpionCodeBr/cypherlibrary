"""Full shelf backup and restore (``backup`` / ``restore``).

``doctor`` can tell an operator their shelf is damaged, and a
catalog bundle can carry the catalog by file — but neither brings a
shelf back: a bundle holds no work bytes and no keys, so the advice
"restore a backup" was empty until the backup itself existed. This
module is that backup: one zip archive holding the shelf's state
files and chunk files exactly as they are on disk, with a manifest
naming every file's size and SHA-256, restorable into a fresh
directory without loading a node.

Both directions work directly on the data directory, like
:mod:`cypherlibrary.doctor`, and never construct a
:class:`~cypherlibrary.node.Node`: loading a node creates
directories, rewrites derived state, and refuses to start on some
corrupt files, and a backup of a damaged shelf must still be
possible. It must not be silent about the damage, though: a chunk
file's name is the SHA-256 of its bytes, and the hash pass that
builds the manifest already computes that hash, so creating a
backup checks every chunk against its name at no extra reading
cost and reports, by title, the works that are already damaged or
incomplete on disk (hidden clients 2026-12-18: one flipped byte
used to ride a silent copy whose manifest hashed the rotten bytes,
so the copy looked checked and healthy). The copy is still made —
the healthy works deserve it — but never dressed as a healthy
shelf; the window warns before the download and asks, and the
terminal prints the same names. Backup changes nothing on the
shelf; restore writes only
into a target that does not exist yet or is an empty directory
(move the old shelf aside yourself; there is no overwrite and no
merging), extracting into a staging directory and renaming it into
place only after every file has verified against the manifest.

What goes in is an allowlist, not a directory sweep: the known
state files, ``chunks/<64-hex>`` files, and — only when the operator
asks with ``include_keys`` — ``curator.key`` / ``node.key``. The
derived ``fulltext_index.json`` is left out (it is rebuilt from the
works; carrying it would only carry a stale shadow of them).
Unknown files and symlinks are skipped and reported, never silently
included or followed — and that stays true if a file is swapped for
a symlink (or the ``chunks`` directory for a link to somewhere else)
between the inventory and the read: shelf files are opened relative
to pinned directory descriptors with ``O_NOFOLLOW``, must still be
the regular file the inventory saw, and a swap aborts the backup
instead of archiving outside content under a shelf name. The
inventory itself streams, so a shelf directory flooded with unknown
files costs bounded memory and a bounded skipped report, and the
total-size cap is checked from file sizes before any byte is hashed.

Honest limits. The archive is **not encrypted**: with
``include_keys`` it is as sensitive as the keys themselves — anyone
holding the file can sign as you — so store it like a key;
encrypting it is the operator's job for now. The manifest hashes
prove internal consistency: they catch corruption and truncation,
and a file altered without its manifest entry. They do not prove
authenticity against someone who rewrites both a file and the
manifest to match — nothing in the archive is signed. Restore
therefore treats the archive as hostile input (path allowlist, no
traversal, no symlinks, entry/size caps, verify-while-streaming),
but a backup from an untrusted source can still restore a shelf
full of someone else's catalog; ``doctor`` after restore checks
signatures and hashes, not whose shelf it was. A backup on the same
disk as the shelf protects against neither disk failure nor theft;
keep a copy somewhere else.

Restore also bounds what the archive can make the operator's own
machine do after the files land: the manifest's ``created_at`` may
not sit implausibly far in the future (an unbounded stamp used to
restore fine and then crash the CLI printing the date, so the
post-restore ``doctor`` never ran), the entry-count cap is read
from the zip end-of-central-directory before the central directory
is parsed into memory, files the shelf keeps private (the keys and
``reading.json`` and ``display.json``) come back owner-only
whatever the umask, and the
target is re-checked just before the staging directory moves into
place, so a directory that appeared during extraction is never
silently replaced.

A copy cut short — an interrupted copy to an external drive, the
commonest accident of all — has no central directory, so
``zipfile`` refuses it whole even though its local entries are
still there and every chunk would be hash-checked anyway (hidden
clients 2026-12-18: half a copy restored zero works, in English).
Restore therefore salvages such a prefix: it walks the local file
headers in order, under the same entry and byte caps, and submits
everything present to exactly the checks a whole archive gets —
the backup manifest must be present and intact, traversal,
duplicates, encryption, and entries the manifest does not list
still refuse the whole file, each entry decompresses no further
than the size the manifest allotted it (a zip bomb stops there),
a chunk enters only when its bytes hash to the manifest and to
its own name, and state or key bytes that do not verify never
enter at all. What cannot be proved is named, never guessed: the
catalog (``records.json`` and ``manifests.json``) must verify, or
the salvage refuses in plain Portuguese, because proved blocks
without a catalog say neither which books they are nor in what
order they assemble; other state files that are missing or
unverified are listed as lost instead of condemning the books,
and missing or half-cut chunks go to the same named quarantine.
So that a cut keeps what matters first, a new copy is written
manifest, catalog, keys, the rest of the state, then chunks —
copies written before that order kept the catalog last, and one
of those cut in the middle genuinely cannot give its books back,
which the refusal says instead of pretending otherwise.
Every entry also answers to the real size of its kind before its
bytes are touched: a chunk no larger than the largest chunk the
protocol writes (``MAX_CHUNK_SIZE``), a state file no larger than
the shelf's own state cap, a key no larger than a key file, the
backup manifest under its own cap already. The manifest's
allotment used to be the only per-entry bound, so a truncated copy
that fit in an e-mail could allot one chunk 256 MiB of deflated
zeros and have the quarantine write every byte (measured
2026-12-18). An oversized chunk is now quarantined by name
without its content being decompressed or written — the books
that prove themselves still come back, and the bytes stay in the
copy the person holds, which nothing here touches; oversized
state refuses a whole archive (and a salvage's catalog) in plain
Portuguese, or is named as lost in a salvage, exactly where
unverified state already went. Creating a backup mirrors it: a
state or key file past its real size refuses up front, instead of
writing an archive no restore would take, and an oversized chunk
on disk is named as damage even when it hashes to its name,
because the shelf itself refuses to read it.
Remaining limits: a writer racing the final
rename itself can still win that last instant, file modes other
than the private files are not preserved (state returns at the
usual 0644 subject to umask, directories 0755), and whoever can
write the shelf directory can replace its files outright, as with
every other shelf-state surface.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import struct
import tempfile
import time
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from .identity import MAX_KEY_FILE_BYTES
from .statefile import MAX_STATE_FILE_BYTES, loads_bounded_json
from .work import MAX_CHUNK_SIZE, is_hex, is_valid_work_id

BACKUP_FORMAT = "cypherlibrary-backup/1"
MANIFEST_NAME = "cypherlibrary-backup.json"

# The shelf's own files, by name. Anything else in the data
# directory is not part of the format and is reported as skipped
# rather than swept into the archive.
STATE_FILES = (
    "records.json",
    "collections.json",
    "manifests.json",
    "pinned.json",
    "pending.json",
    "peers.json",
    "holdings.json",
    "holder_statements.json",
    "trust.json",
    "policy.json",
    "declined.json",
    "pledges.json",
    "key_statements.json",
    "reading.json",
    "display.json",
    "drafts.json",
    "notes.json",
    "follows.json",
)
KEY_FILES = ("curator.key", "node.key")
# Files the shelf itself keeps owner-only: the keys, reading.json
# (what someone reads stays private), display.json (personal
# reader settings), and drafts.json (unpublished words; the
# backup is the owner's, so the draft rides it labelled as what
# it is rather than being lost in a restore) — their writers save
# through an exclusively created 0600 temporary file. A restore
# must not widen them to the umask's idea of a state file.
PRIVATE_FILES = KEY_FILES + ("reading.json", "display.json",
                             "drafts.json", "follows.json")
# Derived data: rebuilt from the held works, so a backup neither
# needs it nor should carry a stale copy of it.
DERIVED_FILES = ("fulltext_index.json", "fulltext_index.key",
                 "render_cache.json", "render_cache.key",
                 "reputation.json")
# Local network state: a PCP mapping nonce names a lease on one
# gateway from one address; after a restore it is stale, and the
# nonce itself is kept owner-only on disk, so a plain backup
# archive does not carry it. Re-running map-port makes a fresh
# mapping; an old one expires with its lease.
# relay.json likewise: it holds the secret that claims this
# shelf's relay address, so a plain backup does not carry it;
# a restored shelf registers a fresh relay identity.
# stocking.json likewise: it says a starter stocking on this
# machine never finished, so reopening here can admit and continue
# it; a restored shelf simply holds the works it holds, and the
# starter button finishes the rest without any marker's say-so.
# stocking.lock likewise: it is only the live cross-process
# stocking lock's file; its bytes mean nothing anywhere else.
LOCAL_FILES = ("pcp-mapping.json", "relay.json", "stocking.json",
               "stocking-consented.json", "stocking.lock")

# Restore caps, checked against declared sizes before anything is
# extracted and against actual bytes while streaming. Generous —
# a real shelf is the point — but bounded, so a hostile archive
# cannot fill the disk before anyone looks at it. Module constants
# so tests can shrink them. The total alone never bounded one
# entry, though: a manifest could allot a single chunk hundreds of
# mebibytes of deflated zeros and the quarantine would faithfully
# write them all (measured 2026-12-18: a 264 KB truncated copy
# landed 256 MiB). Each entry therefore also answers to the real
# size of its kind — see _entry_size_cap — and an entry past that
# is never decompressed or written at all. What the total still
# allows is declared plainly: many entries each of a real size, up
# to a genuinely large shelf.
MAX_BACKUP_ENTRIES = 200_000
MAX_BACKUP_TOTAL_BYTES = 256 * 1024**3
MAX_MANIFEST_BYTES = 64 * 1024**2
# The skipped report is bounded like every other scan of a
# travelled directory: a shelf flooded with unknown files must not
# turn `backup` into an unbounded list in memory and on the
# terminal. Past this many, skipped files are counted, not named.
MAX_SKIPPED_REPORTED = 1_000
# A manifest dated far in the future is not a backup this machine
# can make sense of (and an unbounded stamp crashed the CLI after
# the restore landed). One day of clock skew, the same allowance
# key statements and pledges take.
MAX_CREATED_FUTURE_SKEW = 86_400
_BLOCK = 1024 * 1024
# Catalog before everything, keys next; see _inventory.
_STATE_ORDER = {"records.json": 0, "manifests.json": 1,
                "curator.key": 2, "node.key": 3}
_SUPPORTED_COMPRESSION = frozenset({
    zipfile.ZIP_STORED,
    zipfile.ZIP_DEFLATED,
    zipfile.ZIP_BZIP2,
    zipfile.ZIP_LZMA,
})


class BackupError(ValueError):
    """The backup cannot be written, or the archive is not a
    readable, trustworthy-enough shelf backup to restore.

    Every failure — missing shelf, existing destination, corrupt
    zip, hostile entry, hash mismatch — arrives as this error with
    a plain message, never a traceback, and a failed restore leaves
    the target untouched or absent.
    """


@dataclass(frozen=True)
class SkippedFile:
    """One thing in the data directory the backup left out, and why."""

    path: str
    reason: str


@dataclass
class BackupReport:
    files: int
    total_bytes: int
    includes_keys: bool  # key files actually in the archive
    skipped: list[SkippedFile] = field(default_factory=list)
    # Skipped files past MAX_SKIPPED_REPORTED: counted, not named.
    skipped_omitted: int = 0
    # Damage already on disk when the copy was made: chunks whose
    # bytes no longer hash to their name, and held works damaged or
    # incomplete, named by title up to MAX_DAMAGE_REPORTED. A copy
    # of a damaged shelf is still worth making; pretending it is
    # healthy is the defect these fields exist to prevent.
    corrupt_chunks: int = 0
    unreferenced_corrupt_chunks: int = 0
    damaged_works: list[DamagedWork] = field(default_factory=list)
    damaged_works_total: int = 0

    @property
    def damaged(self) -> bool:
        return bool(self.corrupt_chunks or self.damaged_works_total)


# Damage is named, but the naming is bounded like every other
# report here: a shelf with ten thousand rotten works must not
# turn a warning page or a terminal into an unbounded list. Past
# this many, damaged works and quarantined chunks are counted.
MAX_DAMAGE_REPORTED = 100
# Where a restore puts chunk bytes that did not verify: inside the
# restored shelf, beside (never inside) chunks/, so the node never
# serves them, a later backup reports the folder as skipped rather
# than carrying rot forward, and nothing is silently deleted.
QUARANTINE_DIR = "quarantine"


@dataclass(frozen=True)
class DamagedWork:
    """One work whose held bytes are not whole, named for a person.

    ``title`` is the catalog's own words (untrusted text: escape or
    sanitise it at whatever surface shows it), empty when no record
    names the work. ``corrupt_chunks`` are present but do not hash
    to their name (or, on restore, did not verify against the
    archive); ``missing_chunks`` are not there at all.
    """

    work_id: str
    title: str
    corrupt_chunks: int
    missing_chunks: int
    total_chunks: int


@dataclass(frozen=True)
class QuarantinedChunk:
    """One chunk a restore refused to import as a held work's bytes.

    ``reason`` is a stable code the surfaces translate:
    ``missing`` (listed, absent from the archive), ``mismatch``
    (bytes disagree with the backup manifest), ``unreadable`` (the
    archive entry itself cannot be read whole — bad CRC, broken
    compression), or ``not_its_name`` (the manifest agrees, so the
    damage predates the backup, but the bytes do not hash to the
    chunk name), ``truncated`` (the copy was cut short inside
    this chunk), or ``oversize`` (the manifest allotted it more
    than any chunk the protocol writes, so its content was never
    decompressed or written). ``kept`` says whether the bytes that
    could be read are preserved under ``quarantine/``.
    """

    chunk_id: str
    reason: str
    kept: bool


@dataclass
class RestoreReport:
    files: int
    total_bytes: int
    includes_keys: bool  # key files actually restored
    created_at: int = 0
    # Chunks that did not verify, quarantined instead of condemning
    # the whole shelf; named up to MAX_DAMAGE_REPORTED, counted in
    # full. Works are judged from the restored catalog/manifests:
    # whole means every chunk present and verified.
    quarantined: list[QuarantinedChunk] = field(default_factory=list)
    quarantined_total: int = 0
    damaged_works: list[DamagedWork] = field(default_factory=list)
    damaged_works_total: int = 0
    works_total: int = 0
    works_whole: int = 0
    # The archive had no readable central directory (a copy cut
    # short, or its tail damaged) and what came back was salvaged
    # from the local entries that were still there, each one
    # verified exactly as in a whole archive.
    salvaged: bool = False
    # Salvage only: state or key files the manifest lists that
    # were missing, cut, oversized for their kind, or did not
    # verify, so they did not come back. Unverified state is
    # never imported and never kept aside either — drafts,
    # reading progress, and keys are
    # private, and the copy the person holds still has the bytes;
    # they are named here and in the quarantine note instead.
    lost_state_files: list[str] = field(default_factory=list)


def _is_chunk_path(path: str) -> bool:
    return path.startswith("chunks/") and is_hex(path[len("chunks/"):], 64)


def _entry_size_cap(path: str) -> int:
    """The largest a real file of this kind can be.

    Derived, never invented here: a work manifest's chunk size
    validates at most ``MAX_CHUNK_SIZE`` and the node refuses a
    larger chunk file unread, so no chunk a shelf holds is bigger;
    every state file is read under ``MAX_STATE_FILE_BYTES`` (some
    readers are stricter still, but that is the shelf-wide cap
    doctor and repair already agree on, and a backup stricter than
    the shelf would refuse shelves the shelf itself loads); a key
    file past ``MAX_KEY_FILE_BYTES`` is refused unread by the
    identity loader. The backup manifest has its own
    ``MAX_MANIFEST_BYTES`` where it is read. Read as module globals
    at call time, so tests can shrink a cap instead of writing
    hundreds of mebibytes to cross it.
    """
    if _is_chunk_path(path):
        return MAX_CHUNK_SIZE
    if path in KEY_FILES:
        return MAX_KEY_FILE_BYTES
    return MAX_STATE_FILE_BYTES


def _hash_stream(handle) -> tuple[int, str]:
    hasher = hashlib.sha256()
    size = 0
    while True:
        block = handle.read(_BLOCK)
        if not block:
            break
        size += len(block)
        hasher.update(block)
    return size, hasher.hexdigest()


def _clean_title(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return "".join(char for char in value
                   if char.isprintable()).strip()[:200]


def _assess_works(records_bytes: bytes | None,
                  manifests_bytes: bytes | None,
                  corrupt_ids: set[str],
                  present_ids: set[str],
                  ) -> tuple[list[DamagedWork], int, int, set[str]]:
    """Judge held works from catalog words and chunk verdicts.

    Returns ``(damaged, works_total, works_whole, referenced)``.
    The JSON is shelf state, which travels and can be hostile, so
    anything malformed simply names nothing — the chunk verdicts
    themselves never depend on it. Titles are the catalog's claim,
    shown so a person can recognise their book, never proof of
    anything; signatures are neither checked nor rewritten here
    (``doctor`` owns that question). A work is whole when every
    chunk its manifest names is present and verified; whether the
    chunks together hash to the work ID is ``doctor``'s deeper
    check, not repeated on every copy.
    """
    titles: dict[str, str] = {}
    if records_bytes:
        try:
            records = loads_bounded_json(records_bytes)
        except (ValueError, UnicodeDecodeError):
            records = []
        if isinstance(records, list):
            for item in records:
                if isinstance(item, dict) \
                        and is_valid_work_id(item.get("work_id")) \
                        and item["work_id"] not in titles:
                    titles[item["work_id"]] = _clean_title(
                        item.get("title"))
    manifests = []
    if manifests_bytes:
        try:
            loaded = loads_bounded_json(manifests_bytes)
        except (ValueError, UnicodeDecodeError):
            loaded = []
        if isinstance(loaded, list):
            manifests = loaded
    damaged: list[DamagedWork] = []
    referenced: set[str] = set()
    seen: set[str] = set()
    whole = 0
    for item in manifests:
        if not isinstance(item, dict):
            continue
        work_id = item.get("work_id")
        chunk_ids = item.get("chunk_ids")
        if not is_valid_work_id(work_id) or work_id in seen \
                or not isinstance(chunk_ids, list) \
                or not all(is_hex(chunk, 64) for chunk in chunk_ids):
            continue
        seen.add(work_id)
        unique = set(chunk_ids)
        referenced.update(unique)
        corrupt = len(unique & corrupt_ids)
        missing = len(unique - present_ids - corrupt_ids)
        if corrupt or missing:
            damaged.append(DamagedWork(
                work_id=work_id, title=titles.get(work_id, ""),
                corrupt_chunks=corrupt, missing_chunks=missing,
                total_chunks=len(unique)))
        else:
            whole += 1
    damaged.sort(key=lambda work: (work.title.casefold(),
                                   work.work_id))
    return damaged, len(seen), whole, referenced


# One shelf file the inventory decided to archive: its archive
# path, the name to open it by inside its directory, and whether
# that directory is chunks/ rather than the shelf root.
@dataclass(frozen=True)
class _Included:
    relative: str
    name: str
    in_chunks: bool


class _ShelfDirs:
    """Pinned descriptors for the shelf root and its chunks/.

    The inventory decides what may be archived by looking at names;
    the reads that follow must open those same files, not whatever
    a swap put at the name meanwhile. Opening relative to a pinned
    directory descriptor with ``O_NOFOLLOW`` means a state file
    swapped for a symlink, or chunks/ swapped for a link to another
    directory, refuses instead of archiving outside content under
    a shelf name. The shelf root itself may be a symlink — the
    operator named it — so only what is inside it is pinned.
    Platforms without ``dir_fd`` support fall back to opening by
    path, still ``O_NOFOLLOW`` where the platform has it.
    """

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        self._root_fd: int | None = None
        self._chunks_fd: int | None = None
        self._chunks_tried = False

    def __enter__(self) -> "_ShelfDirs":
        if os.open in os.supports_dir_fd:
            flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
            flags |= getattr(os, "O_NONBLOCK", 0)
            try:
                self._root_fd = os.open(self._data_dir, flags)
            except OSError as error:
                raise BackupError(
                    f"cannot open the shelf directory "
                    f"{self._data_dir}: {error}") from error
        return self

    def __exit__(self, *exc) -> None:
        for descriptor in (self._chunks_fd, self._root_fd):
            if descriptor is not None:
                os.close(descriptor)
        self._chunks_fd = self._root_fd = None

    def _chunks(self) -> int | None:
        if self._root_fd is None:
            return None
        if not self._chunks_tried:
            self._chunks_tried = True
            flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
            flags |= getattr(os, "O_NOFOLLOW", 0)
            flags |= getattr(os, "O_NONBLOCK", 0)
            try:
                self._chunks_fd = os.open(
                    "chunks", flags, dir_fd=self._root_fd)
            except OSError as error:
                raise BackupError(
                    "the chunks directory changed while it was "
                    "being backed up (it is no longer a plain "
                    f"directory inside the shelf: {error}); stop "
                    "the shelf and try again") from error
        return self._chunks_fd

    def open(self, item: _Included) -> tuple[int, os.stat_result]:
        """Open one inventoried file, refusing anything that is no
        longer the plain regular file the inventory saw — a symlink
        swap, a FIFO (opened non-blocking, so it cannot hang the
        backup), a device, a directory."""
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        flags |= getattr(os, "O_NONBLOCK", 0)
        try:
            if item.in_chunks:
                dir_fd = self._chunks()
                if dir_fd is not None:
                    descriptor = os.open(
                        item.name, flags, dir_fd=dir_fd)
                else:
                    descriptor = os.open(
                        self._data_dir / "chunks" / item.name, flags)
            elif self._root_fd is not None:
                descriptor = os.open(
                    item.name, flags, dir_fd=self._root_fd)
            else:
                descriptor = os.open(self._data_dir / item.name, flags)
        except OSError as error:
            raise BackupError(
                f"{item.relative} cannot be read to back it up "
                f"({error}); if it changed while the backup ran, "
                f"stop the shelf and try again") from error
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            os.close(descriptor)
            raise BackupError(
                f"{item.relative} is no longer a regular file; "
                f"refusing to back up whatever replaced it — stop "
                f"the shelf and try again")
        return descriptor, info


def _chunk_survival_order(
        manifests_bytes: bytes | None) -> dict[str, tuple[int, int]]:
    """Where each chunk stands, by work and then inside the work.

    Chunks in hash order make a cut copy the worst copy possible:
    the missing half is scattered across every book, so half a
    shelf of bytes can hold no whole book at all (measured: six
    works cut at the middle, zero whole). By work, a prefix is
    whole books first and one cut book at the edge. The catalog
    words are shelf state and can be malformed; anything unreadable
    simply orders nothing, and those chunks keep hash order after
    the named ones. A chunk shared by two works stands with the
    first.
    """
    order: dict[str, tuple[int, int]] = {}
    if not manifests_bytes:
        return order
    try:
        manifests = loads_bounded_json(manifests_bytes)
    except (ValueError, UnicodeDecodeError):
        return order
    if not isinstance(manifests, list):
        return order
    for work_at, item in enumerate(manifests):
        if not isinstance(item, dict) \
                or not isinstance(item.get("chunk_ids"), list):
            continue
        for chunk_at, chunk_id in enumerate(item["chunk_ids"]):
            if is_hex(chunk_id, 64) and chunk_id not in order:
                order[chunk_id] = (work_at, chunk_at)
    return order


# ------------------------------------------------------------------
# Creating a backup
# ------------------------------------------------------------------

def _inventory(data_dir: Path, include_keys: bool,
               ) -> tuple[list[_Included], list[SkippedFile], int]:
    """Files to archive, what was left out (bounded report), and how
    many skipped files went unnamed past the report bound.

    Allowlist only; symlinks are never followed. The scan streams
    (``os.scandir``) and stores only what the caps allow: included
    files up to the entry cap a restore accepts — past it the
    backup refuses during the scan, not after materialising the
    whole directory — and skipped names up to
    ``MAX_SKIPPED_REPORTED``, counted beyond that.
    """
    included: list[_Included] = []
    skipped: list[SkippedFile] = []
    skipped_omitted = 0

    def skip(path: str, reason: str) -> None:
        nonlocal skipped_omitted
        if len(skipped) < MAX_SKIPPED_REPORTED:
            skipped.append(SkippedFile(path, reason))
        else:
            skipped_omitted += 1

    def include(item: _Included) -> None:
        included.append(item)
        if len(included) + 1 > MAX_BACKUP_ENTRIES:
            raise BackupError(
                f"this shelf has more than the "
                f"{MAX_BACKUP_ENTRIES} files a restore accepts; "
                f"refusing to write an archive that cannot be "
                f"restored")

    def consider(name: str, entry: os.DirEntry) -> None:
        if entry.is_symlink():
            skip(name, "symlink — never followed into a backup")
        elif not entry.is_file(follow_symlinks=False):
            skip(name, "not a regular file")
        else:
            include(_Included(name, name, in_chunks=False))

    try:
        scan = os.scandir(data_dir)
    except OSError as error:
        raise BackupError(
            f"cannot list the shelf directory {data_dir}: {error}"
        ) from error
    with scan:
        for entry in scan:
            name = entry.name
            if name == "chunks" and not entry.is_symlink():
                if not entry.is_dir(follow_symlinks=False):
                    skip(name, "not a directory, so it holds no chunks")
                    continue
                try:
                    with os.scandir(entry.path) as scan:
                        for chunk in scan:
                            relative = f"chunks/{chunk.name}"
                            if chunk.is_symlink():
                                skip(relative,
                                     "symlink — never followed into "
                                     "a backup")
                            elif not chunk.is_file(follow_symlinks=False):
                                skip(relative, "not a regular file")
                            elif not is_hex(chunk.name, 64):
                                skip(relative,
                                     "not a chunk name (64 hex "
                                     "characters), so the shelf "
                                     "ignores it too")
                            else:
                                include(_Included(
                                    relative, chunk.name, in_chunks=True))
                except OSError as error:
                    raise BackupError(
                        f"cannot list {entry.path}: {error}") from error
            elif name == "peers.json":
                # The addresses this shelf learned are this
                # machine's network state, and the backup page
                # says that stays out (hidden clients 0.21.0
                # found it inside). It stays in STATE_FILES so an
                # older backup carrying it still restores; a new
                # backup never takes it, and a restored shelf
                # learns peers again only if the network is
                # turned on.
                skip(name, "peer addresses, excluded — this "
                           "machine's network state stays out of "
                           "the copy; a restored shelf starts "
                           "with the network off")
            elif name in STATE_FILES:
                consider(name, entry)
            elif name in KEY_FILES:
                if include_keys:
                    consider(name, entry)
                else:
                    skip(name, "key file, excluded — pass --include-keys "
                               "to carry it (and then guard the archive "
                               "like the key itself)")
            elif name in DERIVED_FILES:
                skip(name, "derived index, excluded — it is rebuilt "
                           "from the held works after a restore")
            elif name in LOCAL_FILES:
                skip(name, "local network state, excluded — a PCP "
                           "mapping nonce is stale after a restore and "
                           "is kept owner-only; re-run map-port, and "
                           "any old mapping expires with its lease")
            elif entry.is_symlink():
                skip(name, "symlink — never followed into a backup")
            else:
                skip(name, "not a file this shelf format knows; left "
                           "out rather than swept in silently")
    # Writing order is survival order. A copy cut short keeps a
    # prefix, so the catalog comes first (without it, proved
    # blocks name no book), then the keys, then the rest of the
    # state, and the chunks — the bulk, and the only part a cut
    # should be able to take — last. Alphabetical order put the
    # chunks first and records.json last, which made half a copy
    # worthless however many books were whole inside it.
    included.sort(key=lambda item: (
        99 if item.in_chunks else _STATE_ORDER.get(item.relative, 50),
        item.relative))
    skipped.sort(key=lambda item: item.path)
    return included, skipped, skipped_omitted


def create_backup(data_dir: str | Path, dest_path: str | Path, *,
                  include_keys: bool = False,
                  created_at: int | None = None) -> BackupReport:
    """Write a backup archive of the shelf at ``data_dir``.

    Read-only on the shelf and never loads a node, so a damaged
    shelf can still be backed up — damage included, and named in
    the report: every chunk is checked against the hash that is
    its name, and damaged or incomplete works are listed by title
    instead of riding the copy in silence. Refuses a
    missing/non-shelf directory and any existing
    destination: a backup must never quietly overwrite the previous
    one. The archive is written to a temporary file beside the
    destination and moved into place only when complete, so a
    failure leaves no half-written archive behind.
    """
    data_dir = Path(data_dir)
    dest_path = Path(dest_path)
    if not data_dir.is_dir():
        raise BackupError(
            f"no shelf directory at {data_dir}; backup reads an "
            f"existing shelf and never creates one (check --data)")
    if not dest_path.name:
        raise BackupError("the backup destination needs a file name")
    if os.path.lexists(dest_path):
        raise BackupError(
            f"{dest_path} already exists; refusing to overwrite a "
            f"backup — choose a new name or move the old one aside")
    parent = dest_path.parent if str(dest_path.parent) else Path(".")
    if not parent.is_dir():
        raise BackupError(
            f"the backup destination directory {parent} does not "
            f"exist; create it or choose another destination")
    # An archive inside the shelf would be an unknown file in the
    # very directory being inventoried, and restoring it would be
    # restoring the shelf into itself.
    try:
        dest_inside = dest_path.resolve().is_relative_to(
            data_dir.resolve())
    except (OSError, RuntimeError):  # symlink loop and friends
        dest_inside = False
    if dest_inside:
        raise BackupError(
            "the backup destination is inside the shelf directory; "
            "put the archive somewhere else — a backup on the same "
            "disk as the shelf is weak protection anyway")

    included, skipped, skipped_omitted = _inventory(
        data_dir, include_keys)
    if not any(item.relative in STATE_FILES for item in included):
        raise BackupError(
            f"{data_dir} holds no shelf state files "
            f"({', '.join(STATE_FILES[:3])}, ...), so it does not "
            f"look like a shelf; refusing to back up an empty or "
            f"unrelated directory")
    when = int(time.time()) if created_at is None else int(created_at)
    if when < 0 or when > int(time.time()) + MAX_CREATED_FUTURE_SKEW:
        raise BackupError(
            "the backup creation time is not a plausible "
            "timestamp; refusing to write an archive a restore "
            "would refuse")

    # Sizes first, from the opened files themselves: the total cap
    # is decided before a single byte is hashed, so an oversized
    # shelf is refused from its directory listing, not after
    # reading all of it. Each file's identity (device, inode, size)
    # is recorded so the hash and write passes can prove they are
    # still reading the file the inventory saw.
    manifest_files = []
    identities: list[tuple[int, int, int]] = []
    total_bytes = 0
    with _ShelfDirs(data_dir) as shelf:
        for item in included:
            descriptor, info = shelf.open(item)
            os.close(descriptor)
            identities.append(
                (info.st_dev, info.st_ino, info.st_size))
            if not item.in_chunks \
                    and info.st_size > _entry_size_cap(item.relative):
                # A restore refuses state or a key past the real
                # size of its kind, so archiving one would write a
                # copy that cannot come back — refused here, from
                # the size alone, before anything is hashed. An
                # oversized chunk is the opposite case: one rotten
                # block must not hold the shelf hostage, so it rides
                # the copy named as damage below and a restore
                # quarantines it without writing its content.
                raise BackupError(
                    f"{item.relative} is {info.st_size} bytes, more "
                    f"than the {_entry_size_cap(item.relative)} a "
                    f"file of its kind can be on a shelf; refusing "
                    f"to write an archive that cannot be restored "
                    f"— the shelf itself will not read that file, "
                    f"so move it aside or repair the shelf first")
            total_bytes += info.st_size
            if total_bytes > MAX_BACKUP_TOTAL_BYTES:
                raise BackupError(
                    f"this shelf is more than the "
                    f"{MAX_BACKUP_TOTAL_BYTES} bytes a restore "
                    f"accepts; refusing to write an archive that "
                    f"cannot be restored")
        # Hash next, streaming: the manifest is the archive's first
        # entry and must name every file before its bytes follow.
        for item, identity in zip(included, identities):
            descriptor, info = shelf.open(item)
            if (info.st_dev, info.st_ino, info.st_size) != identity:
                os.close(descriptor)
                raise BackupError(
                    f"{item.relative} changed while it was being "
                    f"backed up; stop the shelf and try again so "
                    f"the archive is one moment, not a blend")
            try:
                with os.fdopen(descriptor, "rb") as handle:
                    size, digest = _hash_stream(handle)
            except OSError as error:
                raise BackupError(
                    f"cannot read {item.relative} to back it up: "
                    f"{error}") from error
            if size != identity[2]:
                raise BackupError(
                    f"{item.relative} changed while it was being "
                    f"backed up; stop the shelf and try again so "
                    f"the archive is one moment, not a blend")
            manifest_files.append({
                "path": item.relative, "size": size,
                "sha256": digest,
            })
        # Damage already on disk, judged from the hashes just
        # computed: a chunk's name is the SHA-256 of its bytes, so
        # this costs no extra reading of the works themselves. Only
        # the two small state files that name the works are read
        # again (bounded; past the bound the damage is still
        # counted, just not titled), and only through the same
        # pinned, no-follow open, with the digest re-checked so the
        # words judged are the words archived.
        corrupt_ids = {
            entry["path"][len("chunks/"):]
            for entry in manifest_files
            if _is_chunk_path(entry["path"])
            and (entry["sha256"] != entry["path"][len("chunks/"):]
                 # Larger than any chunk the protocol writes: the
                 # node refuses it unread even when it hashes to
                 # its name, so it is damage, not a held book.
                 or entry["size"] > MAX_CHUNK_SIZE)}
        present_ids = {
            entry["path"][len("chunks/"):]
            for entry in manifest_files
            if _is_chunk_path(entry["path"])}

        def archived_state(name: str) -> bytes | None:
            for item, entry, identity in zip(
                    included, manifest_files, identities):
                if item.relative != name \
                        or entry["size"] > MAX_MANIFEST_BYTES:
                    continue
                descriptor, info = shelf.open(item)
                if (info.st_dev, info.st_ino, info.st_size) != identity:
                    os.close(descriptor)
                    raise BackupError(
                        f"{name} changed while it was being backed "
                        f"up; stop the shelf and try again so the "
                        f"archive is one moment, not a blend")
                with os.fdopen(descriptor, "rb") as handle:
                    data = handle.read(MAX_MANIFEST_BYTES + 1)
                if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                    raise BackupError(
                        f"{name} changed while it was being backed "
                        f"up; stop the shelf and try again so the "
                        f"archive is one moment, not a blend")
                return data
            return None

        manifests_state = archived_state("manifests.json")
        damaged_works, _works, _whole, referenced = _assess_works(
            None, manifests_state, corrupt_ids, present_ids)
        if damaged_works:
            # Titles only when there is damage to name: the healthy
            # path never pays for parsing the catalog.
            damaged_works, _works, _whole, referenced = _assess_works(
                archived_state("records.json"), manifests_state,
                corrupt_ids, present_ids)
        # Survival order, now that the catalog words are in hand:
        # catalog, keys, state, then each work's chunks together
        # in assembling order, orphans last. The manifest lists
        # the files in the order they are written.
        survival = _chunk_survival_order(manifests_state)

        def writing_order(triple):
            item = triple[0]
            if not item.in_chunks:
                return (0, _STATE_ORDER.get(item.relative, 50), 0,
                        item.relative)
            at = survival.get(item.name)
            if at is None:
                return (2, 0, 0, item.relative)
            return (1, at[0], at[1], item.relative)

        triples = sorted(zip(included, manifest_files, identities),
                         key=writing_order)
        included = [triple[0] for triple in triples]
        manifest_files = [triple[1] for triple in triples]
        identities = [triple[2] for triple in triples]
        includes_keys = any(
            item.relative in KEY_FILES for item in included)
        manifest = {
            "format": BACKUP_FORMAT,
            "created_at": when,
            "includes_keys": includes_keys,
            "files": manifest_files,
        }
        manifest_bytes = (
            json.dumps(manifest, ensure_ascii=False, indent=1) + "\n"
        ).encode("utf-8")
        if len(manifest_bytes) > MAX_MANIFEST_BYTES:
            raise BackupError(
                "the backup manifest alone would exceed the size a "
                "restore accepts; refusing to write the archive")

        date_time = time.gmtime(max(when, 315532800))[:6]  # zip epoch floor
        temp_name: str | None = None
        try:
            # mkstemp files are 0600: the archive may hold keys and
            # always holds personal state (reading progress, policy),
            # so it stays owner-only until the operator says otherwise.
            # The prefix is truncated: a destination name near the
            # filesystem's length limit must not make the temporary
            # name exceed it and fail an otherwise fine backup.
            handle, temp_name = tempfile.mkstemp(
                dir=parent, prefix=dest_path.name[:32] + ".",
                suffix=".tmp")
            with os.fdopen(handle, "wb") as raw:
                with zipfile.ZipFile(raw, "w",
                                     zipfile.ZIP_DEFLATED) as archive:
                    info = zipfile.ZipInfo(MANIFEST_NAME, date_time)
                    info.create_system = 3
                    info.external_attr = (stat.S_IFREG | 0o644) << 16
                    info.compress_type = zipfile.ZIP_DEFLATED
                    archive.writestr(info, manifest_bytes)
                    for item, entry, identity in zip(
                            included, manifest_files, identities):
                        relative = item.relative
                        info = zipfile.ZipInfo(relative, date_time)
                        info.create_system = 3
                        mode = 0o600 if relative in PRIVATE_FILES \
                            else 0o644
                        info.external_attr = (stat.S_IFREG | mode) << 16
                        info.compress_type = zipfile.ZIP_DEFLATED
                        # Stream and re-hash, from the same pinned,
                        # no-follow open the hash pass used: a shelf
                        # file that changes — or is swapped for a
                        # symlink — under the backup must abort it,
                        # not produce an archive whose bytes
                        # disagree with its manifest or whose names
                        # hold outside content.
                        descriptor, opened = shelf.open(item)
                        if (opened.st_dev, opened.st_ino,
                                opened.st_size) != identity:
                            os.close(descriptor)
                            raise BackupError(
                                f"{relative} changed while it was "
                                f"being backed up; stop the shelf "
                                f"and try again so the archive is "
                                f"one moment, not a blend")
                        hasher = hashlib.sha256()
                        written = 0
                        with os.fdopen(descriptor, "rb") \
                                as source_handle, \
                                archive.open(info, "w",
                                             force_zip64=True) as out:
                            while True:
                                block = source_handle.read(_BLOCK)
                                if not block:
                                    break
                                written += len(block)
                                hasher.update(block)
                                out.write(block)
                        if written != entry["size"] or \
                                hasher.hexdigest() != entry["sha256"]:
                            raise BackupError(
                                f"{relative} changed while it was being "
                                f"backed up; stop the shelf and try "
                                f"again so the archive is one moment, "
                                f"not a blend")
                raw.flush()
                os.fsync(raw.fileno())
            # Move into place without ever overwriting: link fails if
            # the destination appeared meanwhile. Filesystems without
            # hard links fall back to a checked rename.
            try:
                os.link(temp_name, dest_path)
            except FileExistsError as error:
                raise BackupError(
                    f"{dest_path} already exists; refusing to "
                    f"overwrite a backup") from error
            except OSError:
                if os.path.lexists(dest_path):
                    raise BackupError(
                        f"{dest_path} already exists; refusing to "
                        f"overwrite a backup")
                os.rename(temp_name, dest_path)
                temp_name = None
            else:
                os.unlink(temp_name)
                temp_name = None
        except BackupError:
            raise
        except (OSError, zipfile.BadZipFile, RuntimeError) as error:
            raise BackupError(
                f"cannot write the backup archive {dest_path}: {error}"
            ) from error
        finally:
            if temp_name is not None:
                try:
                    os.unlink(temp_name)
                except OSError:
                    pass
        return BackupReport(
            files=len(included), total_bytes=total_bytes,
            includes_keys=includes_keys, skipped=skipped,
            skipped_omitted=skipped_omitted,
            corrupt_chunks=len(corrupt_ids),
            unreferenced_corrupt_chunks=len(corrupt_ids - referenced),
            damaged_works=damaged_works[:MAX_DAMAGE_REPORTED],
            damaged_works_total=len(damaged_works))


# ------------------------------------------------------------------
# Restoring a backup
# ------------------------------------------------------------------

def _check_entry_name(name: str) -> None:
    """Refuse names that could escape the target directory, before
    the allowlist even gets a say — the message should name the
    actual trick being attempted."""
    if not name:
        raise BackupError("the archive holds an entry with no name")
    if "\\" in name:
        raise BackupError(
            f"archive entry {name!r} uses backslashes; backup "
            f"paths use forward slashes only")
    if name.startswith("/") or (
            len(name) >= 2 and name[1] == ":"
            and name[0].isascii() and name[0].isalpha()):
        raise BackupError(
            f"archive entry {name!r} is an absolute path; a "
            f"backup only ever restores inside the target directory")
    parts = name.rstrip("/").split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise BackupError(
            f"archive entry {name!r} tries to escape the target "
            f"directory; refusing the whole archive")


def _allowed_path(path: str, includes_keys: bool) -> bool:
    if path in STATE_FILES or _is_chunk_path(path):
        return True
    return includes_keys and path in KEY_FILES


def _read_manifest(archive: zipfile.ZipFile,
                   info: zipfile.ZipInfo) -> dict:
    if info.file_size > MAX_MANIFEST_BYTES:
        raise BackupError(
            f"the backup manifest declares {info.file_size} bytes, "
            f"more than the {MAX_MANIFEST_BYTES} a manifest may "
            f"be; refusing before parsing it")
    chunks = []
    read = 0
    try:
        with archive.open(info, "r") as handle:
            while True:
                block = handle.read(_BLOCK)
                if not block:
                    break
                read += len(block)
                if read > MAX_MANIFEST_BYTES:
                    raise BackupError(
                        "the backup manifest is larger than it "
                        "declares; refusing to parse it")
                chunks.append(block)
    except BackupError:
        raise
    except (OSError, EOFError, RuntimeError, NotImplementedError,
            zipfile.BadZipFile, zlib.error) as error:
        raise BackupError(
            f"the backup manifest cannot be read: {error}"
        ) from error
    return _parse_manifest(b"".join(chunks))


def _parse_manifest(data: bytes) -> dict:
    """The manifest's own shape and sanity, shared by a whole
    archive and a salvaged prefix: salvage admits nothing a whole
    restore would refuse."""
    try:
        manifest = loads_bounded_json(data)
    except (ValueError, UnicodeDecodeError) as error:
        raise BackupError(
            f"the backup manifest is not readable JSON: {error}"
        ) from error
    if not isinstance(manifest, dict) or set(manifest) != {
            "format", "created_at", "includes_keys", "files"}:
        raise BackupError(
            "the backup manifest does not have the expected shape "
            "(format, created_at, includes_keys, files)")
    if manifest["format"] != BACKUP_FORMAT:
        raise BackupError(
            f"this is not a {BACKUP_FORMAT} archive "
            f"(manifest format is {manifest['format']!r})")
    if not isinstance(manifest["created_at"], int) or \
            isinstance(manifest["created_at"], bool) or \
            manifest["created_at"] < 0:
        raise BackupError("the backup manifest's created_at is "
                          "not a valid timestamp")
    if manifest["created_at"] > \
            int(time.time()) + MAX_CREATED_FUTURE_SKEW:
        # Refused before anything is extracted: an unbounded stamp
        # used to restore every file and then crash the CLI
        # printing the backup date, so the post-restore doctor
        # audit never ran.
        raise BackupError(
            "the backup manifest's created_at is implausibly far "
            "in the future; refusing an archive whose own date "
            "cannot be trusted (check this machine's clock if the "
            "backup was made on one set ahead)")
    if not isinstance(manifest["includes_keys"], bool):
        raise BackupError("the backup manifest's includes_keys is "
                          "not true or false")
    if not isinstance(manifest["files"], list):
        raise BackupError("the backup manifest's file list is not "
                          "a list")
    return manifest


def _validate_manifest_files(manifest: dict) -> list[dict]:
    includes_keys = manifest["includes_keys"]
    files = manifest["files"]
    if len(files) > MAX_BACKUP_ENTRIES:
        raise BackupError(
            f"the backup manifest lists {len(files)} files, more "
            f"than the {MAX_BACKUP_ENTRIES} a restore accepts")
    seen: set[str] = set()
    total = 0
    for entry in files:
        if not isinstance(entry, dict) or set(entry) != {
                "path", "size", "sha256"}:
            raise BackupError(
                "a backup manifest entry does not have the "
                "expected shape (path, size, sha256)")
        path, size, digest = entry["path"], entry["size"], \
            entry["sha256"]
        if not isinstance(path, str):
            raise BackupError("a backup manifest path is not text")
        _check_entry_name(path)
        if path in seen:
            raise BackupError(
                f"the backup manifest lists {path!r} twice; "
                f"refusing an archive that disagrees with itself")
        seen.add(path)
        if path in KEY_FILES and not includes_keys:
            raise BackupError(
                f"the archive carries the key file {path!r} while "
                f"its manifest says keys are not included; "
                f"refusing an archive that hides a key")
        if not _allowed_path(path, includes_keys):
            raise BackupError(
                f"the backup manifest lists {path!r}, which is "
                f"not a shelf state file, key file, or chunk; a "
                f"restore only ever writes those")
        if not isinstance(size, int) or isinstance(size, bool) \
                or size < 0:
            raise BackupError(
                f"the backup manifest's size for {path!r} is not "
                f"a valid byte count")
        if not is_hex(digest, 64):
            raise BackupError(
                f"the backup manifest's sha256 for {path!r} is "
                f"not a SHA-256 hash")
        total += size
    if total > MAX_BACKUP_TOTAL_BYTES:
        raise BackupError(
            f"the backup declares {total} bytes of shelf, more "
            f"than the {MAX_BACKUP_TOTAL_BYTES} a restore accepts; "
            f"refusing before extracting anything")
    if not any(entry["path"] in STATE_FILES for entry in files):
        raise BackupError(
            "the backup holds no shelf state files, so it does "
            "not look like a shelf backup; refusing to restore it")
    return files


def _declared_entry_count(handle) -> int | None:
    """Entry count from the zip end-of-central-directory, or None.

    ``zipfile`` parses the whole central directory into memory
    before any cap can be checked, so an archive of a few hundred
    thousand empty entries (tens of megabytes on disk) cost
    several hundred megabytes of RAM before the entry cap refused
    it. The count also sits in the end-of-central-directory record
    at the tail — and in the zip64 record it points to when the
    classic fields hold their sentinel values — so it can be read
    and capped first. Anything inconsistent returns None and lets
    ``zipfile`` judge the archive itself; this only ever refuses
    earlier, never admits.
    """
    try:
        handle.seek(0, os.SEEK_END)
        size = handle.tell()
        tail = min(size, 22 + 0xFFFF)
        handle.seek(size - tail)
        data = handle.read(tail)
    except OSError:
        return None
    at = data.rfind(b"PK\x05\x06")
    if at < 0 or at + 22 > len(data):
        return None
    try:
        (_sig, _disk, _cd_disk, _here, total, cd_size, cd_offset,
         comment) = struct.unpack_from("<IHHHHIIH", data, at)
    except struct.error:
        return None
    if at + 22 + comment != len(data):
        return None  # signature inside a comment or trailing junk
    if total != 0xFFFF and cd_size != 0xFFFFFFFF \
            and cd_offset != 0xFFFFFFFF:
        return total
    # Zip64: the locator sits immediately before the classic record
    # and points at the zip64 end-of-central-directory.
    locator_at = size - tail + at - 20
    if locator_at < 0:
        return None
    try:
        handle.seek(locator_at)
        locator = handle.read(20)
        if len(locator) != 20 or locator[:4] != b"PK\x06\x07":
            return None
        (_sig, _disk, zip64_offset, _disks) = struct.unpack(
            "<IIQI", locator)
        if zip64_offset + 56 > size:
            return None
        handle.seek(zip64_offset)
        record = handle.read(56)
        if len(record) != 56 or record[:4] != b"PK\x06\x06":
            return None
        total = struct.unpack_from("<Q", record, 32)[0]
    except (OSError, struct.error):
        return None
    return total


_REASON_PT = {
    "missing": "o bloco não estava no arquivo",
    "mismatch": "os bytes não conferem com a cópia",
    "unreadable": "o trecho do arquivo não pôde ser lido inteiro",
    "not_its_name": "o dano já existia antes da cópia",
    "truncated": "a cópia foi cortada no meio deste bloco",
    "oversize": "a cópia diz que este bloco é maior do que "
                "qualquer bloco que o LIV escreve, então o "
                "conteúdo dele não foi descompactado nem escrito "
                "— os bytes continuam no arquivo da cópia, que "
                "não foi tocado",
}
_REASON_EN = {
    "missing": "the chunk was not in the archive",
    "mismatch": "the bytes disagree with the backup manifest",
    "unreadable": "the archive entry could not be read whole",
    "not_its_name": "the damage predates the backup",
    "truncated": "the copy was cut short inside this chunk",
    "oversize": "the manifest allotted this chunk more than any "
                "chunk the protocol writes, so its content was "
                "never decompressed or written",
}


def _quarantine_note(quarantined: list[QuarantinedChunk],
                     damaged: list[DamagedWork],
                     works_total: int, works_whole: int,
                     salvaged: bool = False,
                     lost_state: list[str] | None = None) -> str:
    """The note left in quarantine/, Portuguese first: the person
    who finds this folder is the shelf's owner, not its operator."""
    lines = [
        "Quarentena da restauração / Restore quarantine",
        "",
        f"Voltaram inteiras {works_whole} de {works_total} obras. "
        "Os blocos abaixo não conferiram, então não entraram como "
        "livro íntegro e também não foram apagados: os bytes que "
        "deram para ler estão nesta pasta, com o nome do bloco e "
        "'.damaged' no fim. Para recuperar uma obra, adicione o "
        "arquivo dela de novo, restaure outra cópia, ou traga o "
        "livro inicial de volta pela ficha dele no LIV.",
        "",
        f"{works_whole} of {works_total} works came back whole. "
        "The chunks below did not verify, so they were neither "
        "imported as a held work nor silently deleted.",
        "",
    ]
    if salvaged:
        lines += [
            "Esta cópia estava cortada (o fim do arquivo não "
            "estava lá, como acontece numa cópia interrompida "
            "para um disco externo). O que voltou foi conferido "
            "por hash, arquivo por arquivo, exatamente como numa "
            "cópia inteira; o que não deu para provar está nomeado "
            "abaixo, e o arquivo cortado que você tem não foi "
            "tocado.",
            "",
        ]
    if lost_state:
        lines += [
            "Estes arquivos da prateleira não voltaram, porque "
            "faltavam na parte que sobrou, não conferiram ou a "
            "cópia dizia que eram maiores do que um arquivo "
            "desses pode ser — "
            "nada sem conferência entra, e chave, rascunho e "
            "progresso sem prova também não ficam guardados aqui: "
            + ", ".join(sorted(lost_state)) + ".",
            "",
        ]
    for work in damaged[:MAX_DAMAGE_REPORTED]:
        name = work.title or work.work_id
        lines.append(
            f"- {name}: {work.corrupt_chunks} bloco(s) não "
            f"conferiram, {work.missing_chunks} faltando, de "
            f"{work.total_chunks}")
    if len(damaged) > MAX_DAMAGE_REPORTED:
        lines.append(
            f"- ... e mais {len(damaged) - MAX_DAMAGE_REPORTED} "
            "obra(s) danificada(s)")
    lines.append("")
    for item in quarantined[:MAX_DAMAGE_REPORTED]:
        lines.append(
            f"- {item.chunk_id}: {_REASON_PT[item.reason]} / "
            f"{_REASON_EN[item.reason]}"
            + ("" if item.kept else " (sem bytes para guardar / "
               "no bytes kept)"))
    if len(quarantined) > MAX_DAMAGE_REPORTED:
        lines.append(
            f"- ... e mais "
            f"{len(quarantined) - MAX_DAMAGE_REPORTED} bloco(s)")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------
# Salvaging a copy cut short
# ------------------------------------------------------------------

# The catalog: which books exist, and which blocks assemble each
# one, in which order. A salvage without both, verified, has
# blocks that name nothing, so it refuses and says so.
CATALOG_FILES = ("records.json", "manifests.json")
# A local header this format writes has a short allowlisted name
# and at most a zip64 extra. Anything far past that is not a header
# to trust offsets from; the walk stops and the prefix before it is
# what can be proved.
_MAX_LOCAL_NAME = 512
_MAX_LOCAL_EXTRA = 8_192


def _catalog_refusal(missing: str,
                     chunks_present: int | None = None) -> str:
    blocks = (f"Os {chunks_present} bloco(s) presentes"
              if chunks_present is not None
              else "Os blocos que sobraram")
    return (
        f"a cópia foi cortada ou danificada antes de o catálogo "
        f"voltar inteiro ({missing} não está íntegro na parte que "
        f"sobrou). {blocks} não dizem, sozinhos, quais livros são "
        f"nem em que ordem se montam — um livro inicial do LIV "
        f"volta pelo próprio LIV, mas um arquivo seu, sem o "
        f"catálogo, não tem nome nem montagem que dê para provar. "
        f"Então nada foi importado como prateleira, porque "
        f"inventar seria pior. O arquivo cortado não foi tocado: "
        f"guarde ele e tente outra cópia, se você tiver. Cópias "
        f"feitas por esta versão guardam o catálogo logo no "
        f"começo, para um corte levar livros do fim, não o "
        f"catálogo.")


@dataclass(frozen=True)
class _EntrySource:
    """One listed file, wherever its bytes are: a whole archive's
    entry or a salvaged local one, opened as a bounded stream."""

    truncated: bool
    opener: object  # callable returning a binary stream context


@dataclass(frozen=True)
class _LocalEntry:
    name: str
    method: int
    data_offset: int
    compressed_size: int  # bytes actually present
    truncated: bool


class _LocalReader:
    """One local entry's bytes, decompressed as they are read.

    Stored and deflated — what this format writes, and what a
    plain rewrite keeps. Decompression never runs ahead of the
    caller: each ``read`` inflates at most what was asked for, and
    the landing stops asking once the manifest's size for the file
    is passed, so an entry that expands without bound costs the
    size the manifest allotted it plus one block, never the disk
    or the memory. A cut deflate stream simply ends early; the
    hash, not this reader, decides what that means.
    """

    def __init__(self, raw, entry: _LocalEntry) -> None:
        self._raw = raw
        self._entry = entry
        self._remaining = entry.compressed_size
        self._buffer = b""
        self._pending = b""
        self._done = False
        self._inflater = zlib.decompressobj(-zlib.MAX_WBITS) \
            if entry.method == zipfile.ZIP_DEFLATED else None

    def __enter__(self) -> "_LocalReader":
        self._raw.seek(self._entry.data_offset)
        return self

    def __exit__(self, *exc) -> None:
        return None

    def read(self, size: int = _BLOCK) -> bytes:
        if self._entry.method == zipfile.ZIP_STORED:
            if self._remaining <= 0:
                return b""
            data = self._raw.read(min(size, self._remaining))
            self._remaining -= len(data)
            return data
        if self._inflater is None:
            raise zlib.error(
                f"compression method {self._entry.method} is not "
                f"read by a salvage")
        while len(self._buffer) < size and not self._done:
            if not self._pending:
                if self._remaining <= 0:
                    self._done = True
                    break
                self._pending = self._raw.read(
                    min(_BLOCK, self._remaining))
                self._remaining -= len(self._pending)
                if not self._pending:
                    self._done = True
                    break
            fed = self._pending
            out = self._inflater.decompress(
                fed, size - len(self._buffer))
            self._pending = self._inflater.unconsumed_tail
            self._buffer += out
            if self._inflater.eof:
                self._done = True
            elif not out and self._pending == fed:
                self._done = True  # no progress is possible
        data, self._buffer = self._buffer[:size], self._buffer[size:]
        return data


def _scan_local_entries(raw) -> list[_LocalEntry]:
    """Local file headers, in order, until the file ends or stops
    making sense.

    Sequential, never a search for signatures inside the data: a
    resync could find a header a book's own bytes happen to spell,
    or one planted there, and nothing after it could be trusted to
    be an entry at all. The price is declared: a header damaged in
    the middle ends the walk, and what came before it is the
    salvage. Entry count is capped exactly as a whole archive's;
    compressed sizes are bounded by the file itself; uncompressed
    sizes in headers are ignored, because the manifest allots each
    file its size and the hash decides the rest. Entries streamed
    with a data descriptor and no size in the header — never what
    this format writes, its file is always seekable — also end the
    walk, since where their data ends cannot be known from the
    header.
    """
    raw.seek(0, os.SEEK_END)
    size = raw.tell()
    entries: list[_LocalEntry] = []
    offset = 0
    while offset + 30 <= size:
        raw.seek(offset)
        header = raw.read(30)
        if len(header) != 30:
            break
        (signature, _version, flags, method, _time, _date, crc,
         compressed, uncompressed, name_len, extra_len) = \
            struct.unpack("<IHHHHHIIIHH", header)
        if signature != 0x04034B50:
            break  # the central directory, or damage: the walk ends
        if not 0 < name_len <= _MAX_LOCAL_NAME \
                or extra_len > _MAX_LOCAL_EXTRA:
            break
        if offset + 30 + name_len + extra_len > size:
            break  # cut inside the header itself
        name_bytes = raw.read(name_len)
        extra = raw.read(extra_len)
        try:
            name = name_bytes.decode(
                "utf-8" if flags & 0x800 else "cp437")
        except UnicodeDecodeError:
            break
        if flags & 0x1:
            raise BackupError(
                f"o trecho {name!r} da cópia está cifrado entrada "
                f"por entrada, e uma cópia do LIV nunca é assim; "
                f"nada foi restaurado")
        zip64 = False
        if compressed == 0xFFFFFFFF or uncompressed == 0xFFFFFFFF:
            zip64 = True
            at = 0
            while at + 4 <= len(extra):
                field, length = struct.unpack_from("<HH", extra, at)
                body = extra[at + 4:at + 4 + length]
                if field == 0x0001:
                    # Only the sentinel fields are present, in the
                    # order uncompressed, compressed.
                    values = [struct.unpack_from("<Q", body, i)[0]
                              for i in range(0, len(body) - 7, 8)]
                    if uncompressed == 0xFFFFFFFF and values:
                        uncompressed = values.pop(0)
                    if compressed == 0xFFFFFFFF and values:
                        compressed = values.pop(0)
                at += 4 + length
            if compressed == 0xFFFFFFFF:
                break  # a zip64 header without its sizes
        if flags & 0x8 and compressed == 0 and crc == 0:
            break  # data descriptor, no size to walk by
        data_offset = offset + 30 + name_len + extra_len
        truncated = data_offset + compressed > size
        entries.append(_LocalEntry(
            name=name, method=method, data_offset=data_offset,
            compressed_size=min(compressed, size - data_offset),
            truncated=truncated))
        if len(entries) > MAX_BACKUP_ENTRIES:
            raise BackupError(
                f"a cópia tem mais de {MAX_BACKUP_ENTRIES} "
                f"trechos, mais do que uma restauração aceita; "
                f"nada foi restaurado")
        if truncated:
            break
        offset = data_offset + compressed
        if flags & 0x8:
            raw.seek(offset)
            if raw.read(4) == b"PK\x07\x08":
                offset += 24 if zip64 else 16
    return entries


def _salvage(raw, archive_path: Path) -> tuple[dict, list[dict], dict]:
    """Manifest, file list, and sources from a copy with no
    readable central directory — or a plain Portuguese refusal
    naming what is missing.

    The proof is the same as a whole archive's, never a weaker
    one: the backup manifest present and intact (it is the first
    thing a copy writes, so a cut that took it took nearly
    everything), no traversal, no duplicates, nothing the manifest
    does not list, and every byte that lands checked against the
    manifest — chunks against their own name as well — in the one
    shared landing. Without the manifest there is no list to check
    the catalog or the keys against, and blocks alone name no
    book, so that case refuses instead of importing on trust.
    """
    entries = _scan_local_entries(raw)
    if not entries:
        raise BackupError(
            f"{archive_path} não é uma cópia de segurança do LIV "
            f"que dê para ler: não achei nele nem um .zip inteiro, "
            f"nem o começo de um. Nada foi restaurado. Confira se "
            f"você escolheu o arquivo certo — a cópia é um arquivo "
            f".zip só, baixado da página de cópia de segurança.")
    by_name: dict[str, _LocalEntry] = {}
    for entry in entries:
        try:
            _check_entry_name(entry.name)
        except BackupError:
            raise BackupError(
                f"um trecho da cópia tenta escrever fora da pasta "
                f"da prateleira ({entry.name!r}); uma cópia do LIV "
                f"nunca faz isso, então o arquivo inteiro foi "
                f"recusado e nada foi restaurado")
        if entry.name in by_name:
            raise BackupError(
                f"a cópia tem {entry.name!r} duas vezes e discorda "
                f"dela mesma; nada foi restaurado")
        if entry.name.endswith("/") and entry.name != "chunks/":
            raise BackupError(
                f"a cópia tem uma pasta que uma prateleira não tem "
                f"({entry.name!r}); nada foi restaurado")
        by_name[entry.name] = entry
    manifest_entry = by_name.get(MANIFEST_NAME)
    if manifest_entry is None or manifest_entry.truncated:
        raise BackupError(
            "a cópia está cortada ou danificada logo no começo: a "
            "lista de conferência dela (o arquivo que diz o hash "
            "de cada livro e de cada parte da prateleira) não está "
            "íntegra na parte que sobrou. Sem essa lista, nada aqui "
            "dá para provar — nem o catálogo, nem a chave, nem "
            "quais blocos formam cada livro — e o LIV não importa "
            "bytes sem prova como se fossem a sua prateleira. Nada "
            "foi restaurado e o arquivo não foi tocado; tente "
            "outra cópia, se você tiver.")
    data = b""
    try:
        with _LocalReader(raw, manifest_entry) as stream:
            while len(data) <= MAX_MANIFEST_BYTES:
                block = stream.read(_BLOCK)
                if not block:
                    break
                data += block
    except zlib.error as error:
        raise BackupError(
            "a lista de conferência da cópia não pôde ser lida "
            f"inteira ({error}); sem ela nada dá para provar, "
            "então nada foi restaurado e o arquivo não foi tocado")
    if len(data) > MAX_MANIFEST_BYTES:
        raise BackupError(
            "a lista de conferência da cópia é maior do que uma "
            "cópia do LIV pode ter; nada foi restaurado")
    try:
        manifest = _parse_manifest(data)
        files = _validate_manifest_files(manifest)
    except BackupError as error:
        raise BackupError(
            "a lista de conferência da cópia não está íntegra, "
            "então nada foi restaurado e o arquivo não foi "
            f"tocado. Detalhe técnico: {error}")
    listed = {entry["path"] for entry in files}
    present = {name for name in by_name
               if name != MANIFEST_NAME and name != "chunks/"}
    extra = sorted(present - listed)
    if extra:
        raise BackupError(
            f"a cópia tem um trecho que a lista de conferência "
            f"dela não nomeia ({extra[0]!r}); um corte não inventa "
            f"arquivo novo, então o arquivo inteiro foi recusado e "
            f"nada foi restaurado")
    chunks_present = sum(1 for name in present
                         if _is_chunk_path(name))
    for name in CATALOG_FILES:
        entry = by_name.get(name)
        if name not in listed or entry is None or entry.truncated:
            raise BackupError(_catalog_refusal(name, chunks_present))
    sources = {
        name: _EntrySource(
            truncated=entry.truncated,
            opener=lambda entry=entry: _LocalReader(raw, entry))
        for name, entry in by_name.items()
        if name != MANIFEST_NAME and name != "chunks/"}
    return manifest, files, sources


def restore_backup(archive_path: str | Path,
                   data_dir: str | Path) -> RestoreReport:
    """Restore the backup at ``archive_path`` into ``data_dir``.

    The archive is hostile input: entry and size caps are checked
    before extraction, every path must be on the shelf allowlist
    (state files, key files only when the manifest admits them,
    ``chunks/<64-hex>``), traversal/symlink/encrypted entries,
    unlisted entries, and damaged or missing state/key files refuse
    the whole archive, and each file streams into a staging
    directory while its size and SHA-256 are verified against the
    manifest — chunks against their own name as well. One rotten
    chunk no longer holds the shelf hostage: unverified chunk bytes
    move to a named ``quarantine/`` folder with a plain-language
    note, never imported as a held work and never silently deleted,
    and everything that verifies is renamed into place. A refused
    restore still leaves the target absent or untouched. The
    target must not exist or be an
    empty directory — restoring over a shelf is the operator's
    explicit move-aside decision, never a merge.
    """
    archive_path = Path(archive_path)
    data_dir = Path(data_dir)
    if data_dir.name in ("", ".", ".."):
        raise BackupError(
            "choose a directory name for the restored shelf "
            "(--data), not the current or parent directory")
    target_existed = os.path.lexists(data_dir)
    if target_existed:
        if data_dir.is_symlink() or not data_dir.is_dir():
            raise BackupError(
                f"{data_dir} already exists and is not a plain "
                f"directory; move it aside and restore into a "
                f"fresh directory")
        try:
            occupied = next(data_dir.iterdir(), None) is not None
        except OSError as error:
            raise BackupError(
                f"cannot examine the restore target {data_dir}: "
                f"{error}") from error
        if occupied:
            raise BackupError(
                f"{data_dir} is not empty; restore never merges "
                f"into or overwrites a shelf — move the old shelf "
                f"aside and restore into a fresh directory")
    # Opened non-blocking and required to be a regular file, so an
    # archive path swapped for a FIFO after any existence check
    # refuses instead of hanging the restore. A symlink to the
    # archive is the operator's own choice and is followed.
    try:
        descriptor = os.open(
            archive_path,
            os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
    except FileNotFoundError as error:
        raise BackupError(
            f"no backup archive at {archive_path}") from error
    except OSError as error:
        raise BackupError(
            f"cannot open the backup archive {archive_path}: "
            f"{error}") from error
    if not stat.S_ISREG(os.fstat(descriptor).st_mode):
        os.close(descriptor)
        raise BackupError(
            f"{archive_path} is not a regular file, so it is not "
            f"a backup archive this restore can read")
    raw = os.fdopen(descriptor, "rb")
    declared = _declared_entry_count(raw)
    if declared is not None and declared > MAX_BACKUP_ENTRIES:
        raw.close()
        raise BackupError(
            f"the archive holds {declared} entries, more than "
            f"the {MAX_BACKUP_ENTRIES} a restore accepts; "
            f"refusing before parsing its central directory")
    raw.seek(0)
    try:
        archive = zipfile.ZipFile(raw, "r")
    except (EOFError, zipfile.BadZipFile,
            zipfile.LargeZipFile):
        # No readable central directory: a copy cut short, its
        # tail damaged, or not a copy at all. The salvage tells
        # those apart and either proves what is there, file by
        # file, or refuses in plain Portuguese naming what is
        # missing — never the old English "not a readable zip
        # archive" over a shelf half present.
        with raw:
            manifest, files, sources = _salvage(raw, archive_path)
            return _land_restore(files, manifest, sources, data_dir,
                                 target_existed, salvaged=True)
    except OSError as error:
        raw.close()
        raise BackupError(
            f"cannot read the backup archive {archive_path}: "
            f"{error}") from error

    with archive, raw:
        infos = archive.infolist()
        if len(infos) > MAX_BACKUP_ENTRIES:
            raise BackupError(
                f"the archive holds {len(infos)} entries, more "
                f"than the {MAX_BACKUP_ENTRIES} a restore accepts; "
                f"refusing before extracting anything")
        declared_total = 0
        by_name: dict[str, zipfile.ZipInfo] = {}
        for info in infos:
            _check_entry_name(info.filename)
            if info.filename in by_name:
                raise BackupError(
                    f"the archive holds {info.filename!r} twice; "
                    f"refusing an archive that disagrees with "
                    f"itself")
            by_name[info.filename] = info
            if info.flag_bits & 0x1:
                raise BackupError(
                    f"archive entry {info.filename!r} is "
                    f"encrypted; backups are plain archives the "
                    f"operator may encrypt as a whole file, not "
                    f"entry by entry")
            if info.compress_type not in _SUPPORTED_COMPRESSION:
                raise BackupError(
                    f"archive entry {info.filename!r} uses a "
                    f"compression method this restore does not "
                    f"read")
            mode = info.external_attr >> 16
            if info.create_system == 3 and mode:
                # Some writers store permission bits only, with no
                # file-type bits; those entries are regular files.
                if stat.S_ISLNK(mode):
                    raise BackupError(
                        f"archive entry {info.filename!r} is a "
                        f"symlink; a restore never creates "
                        f"symlinks inside a shelf")
                if stat.S_IFMT(mode) and not (
                        stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                    raise BackupError(
                        f"archive entry {info.filename!r} is not "
                        f"a regular file; refusing it")
            if info.is_dir() and info.filename != "chunks/":
                raise BackupError(
                    f"archive entry {info.filename!r} is a "
                    f"directory; a shelf backup holds files and "
                    f"at most the chunks/ directory")
            if info.file_size < 0:
                raise BackupError(
                    f"archive entry {info.filename!r} declares a "
                    f"negative size")
            declared_total += info.file_size
        if declared_total > MAX_BACKUP_TOTAL_BYTES + MAX_MANIFEST_BYTES:
            raise BackupError(
                f"the archive declares {declared_total} bytes "
                f"uncompressed, more than a restore accepts; "
                f"refusing before extracting anything")

        manifest_info = by_name.get(MANIFEST_NAME)
        if manifest_info is None or manifest_info.is_dir():
            raise BackupError(
                f"the archive has no {MANIFEST_NAME} manifest, so "
                f"it is not a shelf backup this restore can "
                f"verify")
        manifest = _read_manifest(archive, manifest_info)
        files = _validate_manifest_files(manifest)

        listed = {entry["path"] for entry in files}
        present = {name for name, info in by_name.items()
                   if name != MANIFEST_NAME and not info.is_dir()}
        extra = sorted(present - listed)
        missing_paths = sorted(listed - present)
        missing_state = [path for path in missing_paths
                         if not _is_chunk_path(path)]
        if extra or missing_state:
            # Still the whole archive: an entry the manifest does
            # not list, or a state/key file gone, is not one rotten
            # book — it is an archive that disagrees with itself
            # about what shelf this is. A missing chunk is the
            # opposite: one work's damage, quarantined below by
            # name while everything verified comes back.
            detail = []
            if extra:
                detail.append(
                    f"entries the manifest does not list "
                    f"(e.g. {extra[0]!r})")
            if missing_state:
                detail.append(
                    f"state files the manifest lists but the "
                    f"archive lacks (e.g. {missing_state[0]!r})")
            raise BackupError(
                "the archive and its manifest disagree: "
                + "; ".join(detail)
                + "; refusing the whole archive")
        for entry in files:
            if entry["path"] not in by_name \
                    or _is_chunk_path(entry["path"]):
                continue  # a chunk's disagreement is quarantined
            declared = by_name[entry["path"]].file_size
            if declared != entry["size"]:
                raise BackupError(
                    f"archive entry {entry['path']!r} declares "
                    f"{declared} bytes but the manifest says "
                    f"{entry['size']}; refusing an archive that "
                    f"disagrees with itself")

        sources = {
            name: _EntrySource(
                truncated=False,
                opener=lambda info=info: archive.open(info, "r"))
            for name, info in by_name.items()
            if name != MANIFEST_NAME and not info.is_dir()}
        return _land_restore(files, manifest, sources, data_dir,
                             target_existed, salvaged=False)


def _land_restore(files: list[dict], manifest: dict,
                  sources: dict, data_dir: Path,
                  target_existed: bool,
                  salvaged: bool) -> RestoreReport:
    """Extract, verify, quarantine, and rename into place.

    One landing for a whole archive and a salvaged prefix, so the
    checks can never drift apart: the same manifest hashes, the
    same chunk-name check, the same quarantine, the same staging
    and last-moment target re-check. ``salvaged`` changes only what
    a cut makes unavoidable — a listed file may simply not be
    there, and state other than the catalog that is missing or
    unverified is named as lost instead of condemning every book
    that did prove itself. The catalog itself is never optional.
    """
    # The real size of each kind, before the filesystem is touched
    # at all. The manifest's allotment used to be the only
    # per-entry bound, so a copy that fit in an e-mail could allot
    # one chunk 256 MiB of deflated zeros and the quarantine wrote
    # every byte. State or a key past its kind refuses here where
    # unverified state already refused the whole thing — a whole
    # archive, and a salvage's catalog; the loop below quarantines
    # an oversized chunk by name and names a salvage's other
    # oversized state as lost, in both cases without opening the
    # entry's stream, so the content is never decompressed, let
    # alone written. A zip entry declaring more than the manifest
    # allotted still stops at the allotment while streaming, and
    # the allotment is what is capped here.
    for entry in files:
        relative = entry["path"]
        if _is_chunk_path(relative) \
                or entry["size"] <= _entry_size_cap(relative) \
                or (salvaged and relative not in CATALOG_FILES):
            continue
        raise BackupError(
            f"a cópia diz que {relative} tem {entry['size']} "
            f"bytes, mais do que os {_entry_size_cap(relative)} "
            f"que um arquivo desses pode ter numa prateleira do "
            f"LIV — uma cópia feita pelo LIV nunca é assim, e "
            f"escrever esses bytes só encheria o disco sem provar "
            f"livro nenhum. Nada foi restaurado e o arquivo da "
            f"cópia não foi tocado; tente outra cópia, se você "
            f"tiver.")
    # Everything structural checks out; only now touch the
    # filesystem, and only a staging directory beside the
    # target until every byte verifies.
    parent = data_dir.parent if str(data_dir.parent) else Path(".")
    try:
        parent.mkdir(parents=True, exist_ok=True, mode=0o755)
        staging = Path(tempfile.mkdtemp(
            dir=parent,
            prefix=data_dir.name[:32] + ".restore-"))
    except OSError as error:
        raise BackupError(
            f"cannot prepare a staging directory beside "
            f"{data_dir}: {error}") from error
    total_bytes = 0
    try:
        (staging / "chunks").mkdir()
        if os.name == "posix":
            # Exact, whatever the umask: under umask 0 the
            # chunks directory used to land world-writable.
            (staging / "chunks").chmod(0o755)
        quarantined: list[QuarantinedChunk] = []
        lost_state: list[str] = []
        verified_ids: set[str] = set()
        restored_files = 0
        for entry in files:
            relative = entry["path"]
            is_chunk = _is_chunk_path(relative)
            chunk_id = relative[len("chunks/"):] if is_chunk else ""
            if entry["size"] > _entry_size_cap(relative):
                # Never opened, so never decompressed or written:
                # a chunk larger than any chunk the protocol writes
                # is quarantined by name while the books that prove
                # themselves come back (its bytes stay in the copy
                # the person holds, untouched), and a salvage's
                # oversized state or key is lost by name, like the
                # unverified kind. Fatal oversize was refused
                # before the staging directory existed.
                if is_chunk:
                    quarantined.append(QuarantinedChunk(
                        chunk_id, "oversize", kept=False))
                else:
                    lost_state.append(relative)
                continue
            source = sources.get(relative)
            if source is None:
                if is_chunk:
                    quarantined.append(QuarantinedChunk(
                        chunk_id, "missing", kept=False))
                    continue
                if salvaged and relative not in CATALOG_FILES:
                    lost_state.append(relative)
                    continue
                # A whole archive was checked for this before the
                # staging directory existed, and a salvage checked
                # its catalog; reaching here is either.
                raise BackupError(_catalog_refusal(relative))
            destination = staging / relative
            mode = 0o600 if relative in PRIVATE_FILES else 0o644
            descriptor = os.open(
                destination,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
            if relative in PRIVATE_FILES and os.name == "posix":
                # Exact from the first byte, whatever the
                # umask did: a restored key — and reading.json
                # and display.json,
                # which the shelf keeps just as private — is
                # never group/world-readable, not even until a
                # later chmod.
                os.fchmod(descriptor, 0o600)
            hasher = hashlib.sha256()
            written = 0
            oversize = unreadable = False
            try:
                with os.fdopen(descriptor, "wb") as out, \
                        source.opener() as stream:
                    while True:
                        block = stream.read(_BLOCK)
                        if not block:
                            break
                        if written + len(block) > entry["size"]:
                            # Keep the readable prefix, exactly
                            # the manifest size and never more:
                            # a chunk carrying extra bytes is
                            # quarantined as a mismatch with its
                            # manifest-sized prefix preserved,
                            # not truncated to whatever earlier
                            # reads happened to deliver, and no
                            # entry ever writes past what the
                            # manifest allotted it.
                            block = block[:entry["size"] - written]
                            written += len(block)
                            hasher.update(block)
                            out.write(block)
                            oversize = True
                            break
                        written += len(block)
                        hasher.update(block)
                        out.write(block)
            except OSError as error:
                # The disk, not the archive: a full or failing
                # disk must stop the restore, never be filed
                # as one book's damage.
                raise BackupError(
                    f"cannot extract {relative!r} from the "
                    f"archive: {error}") from error
            except (EOFError, RuntimeError, NotImplementedError,
                    zipfile.BadZipFile, zlib.error) as error:
                if not is_chunk and not salvaged:
                    raise BackupError(
                        f"cannot extract {relative!r} from the "
                        f"archive: {error}") from error
                unreadable = True  # bad CRC, broken compression
            digest = hasher.hexdigest()
            if not is_chunk:
                if unreadable or oversize \
                        or written != entry["size"] or \
                        digest != entry["sha256"]:
                    if salvaged and relative in CATALOG_FILES:
                        raise BackupError(_catalog_refusal(relative))
                    if salvaged:
                        # Named as lost, never imported on trust and
                        # never kept aside: this may be a key, drafts,
                        # or reading progress, and unverified private
                        # bytes belong only in the copy the person
                        # already holds, which nothing here touches.
                        destination.unlink()
                        lost_state.append(relative)
                        continue
                    raise BackupError(
                        f"{relative!r} does not match its "
                        f"manifest size and SHA-256 — the "
                        f"archive is corrupt or was altered "
                        f"after the backup was made; a state or "
                        f"key file is the shelf itself, so "
                        f"nothing was restored")
            else:
                # One rotten chunk used to hold the whole shelf
                # hostage (hidden clients 2026-12-18: 44 whole
                # works, drafts, progress, and the key refused
                # for one block). Unverified bytes are never
                # imported as a held work and never silently
                # deleted: they move to quarantine/, named,
                # and everything that verifies comes back. The
                # chunk's own name is checked too, so damage
                # that predates the backup — manifest faithfully
                # hashing rotten bytes — is caught here as well.
                reason = ""
                if not unreadable and not oversize \
                        and written == entry["size"] \
                        and digest == entry["sha256"] \
                        and digest == chunk_id:
                    pass  # proved, even at the very edge of a cut
                elif source.truncated:
                    reason = "truncated"
                elif unreadable:
                    reason = "unreadable"
                elif oversize or written != entry["size"] \
                        or digest != entry["sha256"]:
                    reason = "mismatch"
                else:
                    reason = "not_its_name"
                if reason:
                    kept = written > 0
                    if kept:
                        folder = staging / QUARANTINE_DIR
                        folder.mkdir(exist_ok=True)
                        if os.name == "posix":
                            folder.chmod(0o755)
                        os.rename(
                            destination,
                            folder / f"{chunk_id}.damaged")
                    else:
                        destination.unlink()
                    quarantined.append(QuarantinedChunk(
                        chunk_id, reason, kept=kept))
                    continue
                verified_ids.add(chunk_id)
            restored_files += 1
            total_bytes += written
        # Name the damage for a person, from the restored
        # catalog words (bounded; malformed state names
        # nothing and changes no verdict).
        def restored_state(name: str) -> bytes | None:
            path = staging / name
            try:
                if not path.is_file() \
                        or path.stat().st_size > MAX_MANIFEST_BYTES:
                    return None
                return path.read_bytes()
            except OSError:
                return None

        quarantined_ids = {item.chunk_id for item in quarantined}
        manifests_state = restored_state("manifests.json")
        damaged_works, works_total, works_whole, _ref = \
            _assess_works(None, manifests_state, quarantined_ids,
                          verified_ids)
        if damaged_works:
            damaged_works, works_total, works_whole, _ref = \
                _assess_works(restored_state("records.json"),
                              manifests_state, quarantined_ids,
                              verified_ids)
        if quarantined or lost_state:
            folder = staging / QUARANTINE_DIR
            folder.mkdir(exist_ok=True)
            if os.name == "posix":
                folder.chmod(0o755)
            (folder / "README.txt").write_text(
                _quarantine_note(quarantined, damaged_works,
                                 works_total, works_whole,
                                 salvaged=salvaged,
                                 lost_state=lost_state),
                encoding="utf-8")
        if os.name == "posix":
            staging.chmod(0o755)
        # Re-check the target at the last moment: extraction
        # can take a while, and a directory that appeared (or
        # stopped being the empty directory that was checked)
        # meanwhile must not be silently replaced by the
        # rename — rename onto an empty directory succeeds.
        if target_existed:
            if data_dir.is_symlink() or not data_dir.is_dir() \
                    or next(data_dir.iterdir(), None) is not None:
                raise BackupError(
                    f"{data_dir} changed while the backup was "
                    f"being restored and is no longer the "
                    f"empty directory that was checked; "
                    f"nothing was restored into it")
        elif os.path.lexists(data_dir):
            raise BackupError(
                f"{data_dir} appeared while the backup was "
                f"being restored; refusing to replace it — "
                f"move it aside and restore again")
        # Verified. Move into place; an empty target directory
        # is removed first, and put back if the rename fails.
        removed_empty = False
        try:
            if target_existed:
                data_dir.rmdir()
                removed_empty = True
            os.rename(staging, data_dir)
        except OSError as error:
            if removed_empty and not os.path.lexists(data_dir):
                try:
                    data_dir.mkdir()
                except OSError:
                    pass
            raise BackupError(
                f"the backup verified but cannot be moved "
                f"into place at {data_dir}: {error}") from error
        staging = None
    finally:
        if staging is not None:
            shutil.rmtree(staging, ignore_errors=True)

    return RestoreReport(
        files=restored_files, total_bytes=total_bytes,
        includes_keys=any(entry["path"] in KEY_FILES
                          and entry["path"] not in lost_state
                          for entry in files),
        created_at=manifest["created_at"],
        quarantined=quarantined[:MAX_DAMAGE_REPORTED],
        quarantined_total=len(quarantined),
        damaged_works=damaged_works[:MAX_DAMAGE_REPORTED],
        damaged_works_total=len(damaged_works),
        works_total=works_total, works_whole=works_whole,
        salvaged=salvaged, lost_state_files=sorted(lost_state))
