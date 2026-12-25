"""Safe repair of a volunteer's shelf (``repair``).

``doctor`` audits read-only; this is the narrow, explicit fix that
follows it. A shelf can end up with corrupt or orphan chunks and
malformed state entries (bit rot, a torn write, a bad restore), and
until now the only supported answers were "sync again" — which
cannot help while a corrupt chunk file sits in the way of the
bookkeeping — or "restore a backup". ``repair`` deletes and
rewrites only what is provably safe to delete or rewrite:

- orphan chunk files no held or pending manifest references;
- referenced chunk files whose bytes do not hash to their name
  (already unusable by anyone; the manifest, pin, and catalog
  record stay, so the work's real way back -- its record page
  for a book that ships with LIV, the original file added again,
  a safety copy, or a shelf this one actually knows -- still
  knows exactly what is missing);
- entries in ``records.json`` / ``collections.json`` /
  ``peers.json`` / ``holder_statements.json`` that fail structural
  parsing or signature verification, plus expired peer
  announcements and holder statements — every valid entry is kept
  exactly as parsed;
- malformed entries in ``pinned.json`` (valid pins are kept even
  when their manifest is missing: repair never silently unpins).

Everything else is reported, never touched: key files and the
fail-closed operator-choice files (``trust.json``,
``policy.json``, ``declined.json``, ``pledges.json``,
``key_statements.json``) — rewriting those could silently unblock
a curator or widen what the shelf pins; ``manifests.json`` and
``pending.json`` content; personal/derived state; unknown files;
and symlinks, which are never followed. A state file that is not
parseable JSON at all (or not a list, or beyond the size cap) is
left exactly as it is and reported as unrepairable here, with the
remedy named. Orphan cleanup is also refused when a manifest file
cannot be read completely: without every manifest, "referenced by
nothing" cannot be proven.

Dry run by default: the report says exactly what would change and
changes nothing. Only ``--apply`` mutates, state files by
write-then-replace in the same directory. Repair cannot recover
lost bytes — deleting a corrupt chunk makes the work incomplete
until a real source brings the chunk back (the record page of a
bundled book, the original file, a safety copy, or a shelf this
one can actually name; never a peer invented for the occasion --
see ``doctor.KnownShelves``) — so the report says to run ``backup``
first and ``doctor`` after, and creates no backup itself.

Exit code: 0 when there is nothing to repair or the repairs
applied cleanly, 1 when unrepairable problems remain (missing
chunks, an unreadable state file, a corrupt fail-closed file, a
symlink repair must not follow, a missing shelf). A dry run that
finds only repairable damage exits 0: nothing is broken beyond
what ``--apply`` fixes.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from .catalog import CatalogRecord, Collection
from .doctor import (KnownShelves, catalog_way_back,
                     known_sync_clause, scan_known_shelves,
                     work_way_back)
from .statefile import MAX_STATE_FILE_BYTES, read_state_json
from .holders import HolderStatement
from .identity import load_identity_file
from .keystatements import KeyStatement
from .notes import SignedNote
from .peers import PeerAnnouncement
from .pledges import MAX_PLEDGE_FUTURE_SKEW, Pledge
from .policy import PinPolicy
from .trust import TrustList, normalize_curator_key
from .work import IntegrityError, Manifest, is_hex, is_valid_work_id

_HASH_BLOCK = 1024 * 1024
# Individual chunk IDs / works are listed up to a cap per category,
# then counted: a shelf with ten thousand orphans needs the count
# and a few examples, not ten thousand lines.
MAX_EXAMPLES = 20

# State files repair may rewrite, dropping only bad entries.
_REWRITABLE = ("records.json", "collections.json", "peers.json",
               "holder_statements.json", "pinned.json")
# Read to know what the chunks mean, never edited in this slice.
_MANIFEST_FILES = ("manifests.json", "pending.json")
# Operator choices that fail closed: reported, never rewritten.
_FAIL_CLOSED = {
    "trust.json": "deleting it means nobody is blocked",
    "policy.json": "deleting it means pin everything offered",
    "declined.json": ("deleting it means a sync you choose to run "
                      "may re-pin works you unpinned"),
    "pledges.json": "deleting it means no pledge binds this shelf",
    "key_statements.json": (
        "deleting it means no curator is treated as revoked or "
        "rotated until statements arrive again from a source you "
        "choose"
    ),
}
# Personal/derived state: never touched; a symlink here blocks
# nothing repair does.
_DERIVED = ("reading.json", "drafts.json", "display.json",
            "holdings.json",
            "fulltext_index.json",
            "fulltext_index.key", "render_cache.json",
            "render_cache.key", "reputation.json")
# The top-level JSON shape each derived file's own loader loads:
# reading.json is a list of entries, every other JSON derived
# file here is an object. A file holding its loader's shape is
# healthy and is never named as not being loaded.
_DERIVED_SHAPES = {"reading.json": list}
_KEY_FILES = (("curator.key", "curator"), ("node.key", "node"))


def _printable(text: object, limit: int = 120) -> str:
    """Untrusted strings (titles, names) reach the terminal: strip
    control characters so a hostile record cannot repaint the
    operator's screen, and bound the length (doctor's approach)."""
    cleaned = "".join(
        char if char.isprintable() else "?" for char in str(text)
    ).strip()
    return cleaned[:limit]


@dataclass
class ChunkRemoval:
    chunk_id: str
    size: int
    reason: str  # "orphan", "corrupt", or "corrupt and wrong size"
    works: list[dict] = field(default_factory=list)  # affected works
    done: bool = False  # actually deleted (apply mode only)

    def to_dict(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "size": self.size,
            "reason": self.reason,
            "works": self.works,
            "done": self.done,
        }


@dataclass
class StateFileRepair:
    filename: str
    kept: int
    dropped: dict = field(default_factory=dict)  # reason -> count
    done: bool = False  # actually rewritten (apply mode only)

    @property
    def dropped_total(self) -> int:
        return sum(self.dropped.values())

    def to_dict(self) -> dict:
        return {
            "filename": self.filename,
            "kept": self.kept,
            "dropped": dict(self.dropped),
            "dropped_total": self.dropped_total,
            "done": self.done,
        }


@dataclass
class RepairIssue:
    """A problem repair cannot fix, with the remedy that can."""

    check: str
    message: str
    remedy: str

    def to_dict(self) -> dict:
        return {"check": self.check, "message": self.message,
                "remedy": self.remedy}


@dataclass
class SkippedFile:
    """Something repair deliberately did not touch. ``blocking``
    means it stands in the way of proving the shelf repaired, so
    it holds the exit code at 1; the rest is information."""

    path: str
    reason: str
    blocking: bool = False

    def to_dict(self) -> dict:
        return {"path": self.path, "reason": self.reason,
                "blocking": self.blocking}


@dataclass
class RepairReport:
    data_dir: str
    apply: bool = False
    shelf_missing: bool = False
    orphan_chunks: list[ChunkRemoval] = field(default_factory=list)
    corrupt_chunks: list[ChunkRemoval] = field(default_factory=list)
    state_files: list[StateFileRepair] = field(default_factory=list)
    unrepairable: list[RepairIssue] = field(default_factory=list)
    skipped: list[SkippedFile] = field(default_factory=list)

    @property
    def actions(self) -> int:
        return (len(self.orphan_chunks) + len(self.corrupt_chunks)
                + len(self.state_files))

    @property
    def unfixable_count(self) -> int:
        """Problems repair cannot fix, counted the way the exit
        code sees them: the unrepairable issues plus the blocking
        skips. The summaries used to count only the first list, so
        a shelf whose only damage was a blocking skip (a central
        file holding null, say) was announced as "nothing to
        repair / 0 problem(s)" in the same run whose exit code
        said 1 (hidden clients on 0.41.0, tech F2)."""
        return len(self.unrepairable) + sum(
            1 for item in self.skipped if item.blocking)

    @property
    def exit_code(self) -> int:
        """1 when unrepairable problems remain (including a missing
        shelf and blocking skips such as symlinks), else 0 —
        whether there was nothing to do, a dry run found only
        repairable damage, or the repairs applied cleanly."""
        if self.shelf_missing or self.unrepairable:
            return 1
        if any(item.blocking for item in self.skipped):
            return 1
        return 0

    @property
    def ok(self) -> bool:
        return self.exit_code == 0

    def summary(self) -> dict:
        return {
            "orphan_chunks": len(self.orphan_chunks),
            "orphan_bytes": sum(c.size for c in self.orphan_chunks),
            "corrupt_chunks": len(self.corrupt_chunks),
            "corrupt_bytes": sum(c.size for c in self.corrupt_chunks),
            "state_files_to_rewrite": len(self.state_files),
            "state_entries_to_drop": sum(
                s.dropped_total for s in self.state_files),
            "unrepairable": len(self.unrepairable),
            "skipped": len(self.skipped),
            "blocking_skipped": sum(
                1 for item in self.skipped if item.blocking),
            # The count the exit code answers to: unrepairable
            # issues plus blocking skips. A reader of only
            # ``unrepairable`` saw 0 on a run whose exit code was
            # 1 (hidden clients on 0.42.0, tech F2 residual);
            # ``problems`` never disagrees with ``exit_code``.
            "problems": self.unfixable_count,
        }

    def to_dict(self) -> dict:
        return {
            "data_dir": self.data_dir,
            "apply": self.apply,
            "shelf_missing": self.shelf_missing,
            "ok": self.ok,
            "exit_code": self.exit_code,
            "summary": self.summary(),
            "orphan_chunks": [c.to_dict() for c in self.orphan_chunks],
            "corrupt_chunks": [c.to_dict() for c in self.corrupt_chunks],
            "state_files": [s.to_dict() for s in self.state_files],
            "unrepairable": [i.to_dict() for i in self.unrepairable],
            "skipped": [s.to_dict() for s in self.skipped],
        }


class _Repair:
    def __init__(self, path: Path, apply: bool, now: int) -> None:
        self.path = path
        self.apply = apply
        self.now = now
        self.report = RepairReport(data_dir=str(path), apply=apply)
        # Parsed state, filled in as checks run.
        self.titles: dict[str, str] = {}
        self.manifests: dict[str, Manifest] = {}
        self.pending: dict[str, Manifest] = {}
        self.manifests_complete = True
        self.manifests_file_unusable = False
        self.pinned: set[str] = set()
        # Planned state rewrites: filename -> (kept entries, stamp)
        # where stamp is (size, mtime_ns) at read time, re-checked
        # before replacing so a file changed under us is not lost.
        self._rewrites: dict[str, tuple[list, tuple[int, int]]] = {}
        # Chunk inventory: chunk ID -> (size, mtime_ns).
        self.chunk_files: dict[str, tuple[int, int]] = {}
        # Shelves this one can actually name; the only license to
        # mention a peer in any remedy below.
        self.known = (scan_known_shelves(path, now)
                      if path.is_dir() else KnownShelves())

    # -- report helpers ----------------------------------------------
    def issue(self, check: str, message: str, remedy: str) -> None:
        self.report.unrepairable.append(
            RepairIssue(check, message, remedy))

    def skip(self, path: str, reason: str, *, blocking: bool = False) -> None:
        self.report.skipped.append(SkippedFile(path, reason, blocking))

    @staticmethod
    def _derived_way_back(filename: str) -> str:
        """How a derived file's contents come back, per file.

        Every derived file but one is honestly disposable. The
        exception is reading.json: opening LIV keeps an
        unreadable original aside under a dated
        reading.json.damaged- name and brings back the complete
        records that still check out, so deleting it first --
        which this report used to call safe, against the
        doctor's advice on the same file (hidden clients on
        0.42.8, tech N1) -- would destroy exactly the original
        that recovery reads. Both reports now give the one
        advice the doctor gives."""
        if filename == "reading.json":
            return ("do not delete it -- open LIV and it keeps "
                    "the damaged original aside under a dated "
                    "reading.json.damaged- name and brings back "
                    "the complete records that still check out")
        return ("deleting it is safe -- it is rebuilt or "
                "restarted empty")

    # -- state files ---------------------------------------------------
    def read_state(self, filename: str, *, blocking_symlink: bool = True):
        """Parsed JSON for a state file, or None when absent or
        unusable. Unusable is reported (never repaired by guessing):
        a symlink is skipped unfollowed, an oversize or unparseable
        file is unrepairable here. Returns (data, stamp)."""
        file = self.path / filename
        try:
            info = file.lstat()
        except FileNotFoundError:
            return None, None
        except OSError as error:
            self.issue("state-file",
                       f"{filename} cannot be examined: {_printable(error)}",
                       "check the file's permissions and the disk's "
                       "health, then run repair again")
            return None, None
        if stat.S_ISLNK(info.st_mode):
            self.skip(filename,
                      "is a symbolic link; repair never follows "
                      "symlinks, so its contents were not read or "
                      "changed — replace it with a regular file "
                      "yourself if that is what you mean",
                      blocking=blocking_symlink)
            return None, None
        if not stat.S_ISREG(info.st_mode):
            self.issue("state-file",
                       f"{filename} is not a regular file",
                       "move it aside yourself and restore the file "
                       "from a safety copy (backup), or let the "
                       "shelf start without what it held")
            return None, None
        if info.st_size > MAX_STATE_FILE_BYTES:
            self.issue("state-file",
                       f"{filename} is {info.st_size} bytes, larger "
                       f"than any state file this shelf writes; "
                       f"repair will not parse or rewrite it",
                       "restore it from a safety copy (backup), or "
                       "move it aside yourself and let the shelf "
                       "start without what it held")
            return None, None
        try:
            data = read_state_json(file)
        except (OSError, ValueError) as error:
            if filename in _FAIL_CLOSED:
                remedy = (
                    f"the shelf refuses to start while this file is "
                    f"unreadable, and repair never rewrites operator "
                    f"choices; fix it, restore a backup, or delete "
                    f"it yourself ({_FAIL_CLOSED[filename]})"
                )
            elif filename in _MANIFEST_FILES:
                remedy = (
                    "repair never edits pending downloads; restore "
                    "the file from a safety copy (backup) from "
                    "before the damage, or let the shelf fetch the "
                    "missing parts again on the next sync — until "
                    "then orphan chunks cannot be proven orphan "
                    "and are left alone"
                    if filename == "pending.json" else
                    "repair never edits manifests; restore the file "
                    "from a safety copy (backup) from before the "
                    "damage, or add the original files again in "
                    "LIV, which rebuilds a work's manifest from its "
                    "own bytes — until then orphan chunks cannot be "
                    "proven orphan and are left alone"
                )
            else:
                remedy = (
                    "repair will not guess at an unreadable file; "
                    "restore it from a safety copy (backup), or "
                    "move it aside yourself and let the shelf start "
                    "without what it held; "
                    + catalog_way_back(self.known)[0]
                )
            self.issue("state-file",
                       f"{filename} is not readable JSON "
                       f"({_printable(error)}); it was left exactly "
                       f"as it is",
                       remedy)
            return None, None
        return data, (info.st_size, info.st_mtime_ns)

    def read_list(self, filename: str, **kwargs):
        """(entries, stamp) for a list state file; entries is None
        when absent or unusable (already reported)."""
        before = (len(self.report.unrepairable),
                  len(self.report.skipped))
        data, stamp = self.read_state(filename, **kwargs)
        if data is None:
            # A file holding the JSON value null parses cleanly to
            # None, which read_state cannot tell apart from an
            # absent file -- so a central list file truncated to
            # null was skipped in silence and repair answered
            # "nothing to repair" without ever naming it, while
            # doctor (correctly) reported the same file as a
            # problem (hidden clients on 0.40.13, tech F4). Repair
            # still never rewrites such a file; now it names it,
            # with why it was left alone, in the skipped list.
            if before == (len(self.report.unrepairable),
                          len(self.report.skipped)) \
                    and os.path.lexists(self.path / filename):
                # Blocking: every file read through here is
                # central state (catalog, pins, operator choices
                # that fail closed, manifests), and doctor calls
                # the same null a problem with exit 1 -- a
                # non-blocking skip let repair answer "nothing
                # to repair", ok, exit 0 over damage that can
                # keep the shelf from starting at all (hidden
                # clients on 0.40.16, tech A1/M1). Derived files
                # are named elsewhere, never through here, and
                # stay non-blocking there.
                self.skip(
                    filename,
                    "holds the JSON value null, not the list this "
                    "file should hold; repair never rewrites it, "
                    "so it was left exactly as it is -- restore "
                    "it from a safety copy (backup), or move it "
                    "aside yourself and let the shelf start "
                    "without what it held",
                    blocking=True)
            return None, None
        if not isinstance(data, list):
            if filename in _FAIL_CLOSED:
                remedy = (
                    f"the shelf refuses to start while this file is "
                    f"unreadable, and repair never rewrites operator "
                    f"choices; fix it, restore a backup, or delete "
                    f"it yourself ({_FAIL_CLOSED[filename]})"
                )
            elif filename in _MANIFEST_FILES:
                remedy = (
                    "repair never edits pending downloads; restore "
                    "the file from a safety copy (backup) from "
                    "before the damage, or let the shelf fetch the "
                    "missing parts again on the next sync"
                    if filename == "pending.json" else
                    "repair never edits manifests; restore the file "
                    "from a safety copy (backup) from before the "
                    "damage, or add the original files again in "
                    "LIV, which rebuilds a work's manifest from its "
                    "own bytes"
                )
            else:
                remedy = (
                    "repair will not guess at an unreadable file; "
                    "restore it from a safety copy (backup), or "
                    "move it aside yourself and let the shelf start "
                    "without what it held; "
                    + catalog_way_back(self.known)[0]
                )
            self.issue("state-file",
                       f"{filename} should hold a JSON list but "
                       f"does not; it was left exactly as it is",
                       remedy)
            return None, None
        return data, stamp

    # -- files repair reports but never touches ------------------------
    def check_keys(self) -> None:
        for filename, label in _KEY_FILES:
            file = self.path / filename
            try:
                info = file.lstat()
            except FileNotFoundError:
                continue
            except OSError as error:
                self.issue("key-file",
                           f"{filename} cannot be examined: "
                           f"{_printable(error)}",
                           "check the file's permissions and the "
                           "disk's health")
                continue
            if stat.S_ISLNK(info.st_mode):
                self.skip(filename,
                          "is a symbolic link; repair never follows "
                          "symlinks and never touches key files, so "
                          "the key was not read or changed",
                          blocking=True)
                continue
            try:
                load_identity_file(file, tighten_permissions=False)
            except (OSError, ValueError):
                self.issue("key-file",
                           f"{filename} is present but is not a "
                           f"usable {label} key; repair never "
                           f"touches key files",
                           f"restore it from your backup; without it "
                           f"this shelf cannot publish as the same "
                           f"{label} identity, and a new key is a "
                           f"new pseudonym")

    def note_null_object(self, filename: str) -> None:
        """Name a fail-closed object file holding the JSON value
        null. read_state returns None for an absent file and for
        a file whose parsed value IS null, so the checks below
        saw nothing at all: repair answered "nothing to repair",
        exit 0, over a file doctor reproves and the shelf refuses
        to start with (hidden clients on 0.40.16, tech A1).
        Repair still never rewrites operator choices; it names
        the file as a problem repair cannot fix."""
        if not os.path.lexists(self.path / filename):
            return
        for issue in self.report.unrepairable:
            if filename in issue.message:
                return
        for item in self.report.skipped:
            if item.path == filename:
                return
        self.issue(
            "state-file",
            f"{filename} holds the JSON value null, not the "
            f"object this file should hold; the shelf refuses "
            f"to start and repair never rewrites it",
            f"fix it, restore a backup, or delete it yourself "
            f"({_FAIL_CLOSED[filename]})")

    def check_fail_closed_files(self) -> None:
        trust, _ = self.read_state("trust.json")
        if trust is None:
            self.note_null_object("trust.json")
        if trust is not None:
            try:
                TrustList.from_dict(trust)
            except Exception as error:
                self.issue("state-file",
                           f"trust.json is not a valid blocklist "
                           f"({_printable(error)}); the shelf "
                           f"refuses to start and repair never "
                           f"rewrites it",
                           "fix it, restore a backup, or delete it "
                           "yourself (deleting it means nobody is "
                           "blocked)")
        policy, _ = self.read_state("policy.json")
        if policy is None:
            self.note_null_object("policy.json")
        if policy is not None:
            try:
                PinPolicy.from_dict(policy)
            except Exception as error:
                self.issue("state-file",
                           f"policy.json is not a valid pinning "
                           f"policy ({_printable(error)}); the "
                           f"shelf refuses to start and repair "
                           f"never rewrites it",
                           "fix it, restore a backup, or delete it "
                           "yourself (deleting it means pin "
                           "everything offered)")
        declined, _ = self.read_list("declined.json")
        if declined is not None:
            bad = sum(1 for item in declined
                      if not is_valid_work_id(item))
            if bad:
                self.issue("state-file",
                           f"declined.json holds {bad} entr"
                           f"{'y' if bad == 1 else 'ies'} that are "
                           f"not work IDs; the shelf refuses to "
                           f"start rather than silently drop an "
                           f"unpin decision, and repair never "
                           f"rewrites this file",
                           "fix the file, restore a backup, or "
                           "delete it yourself (deleting it means "
                           "a sync you choose to run may re-pin works you "
                           "unpinned)")
        pledges, _ = self.read_list("pledges.json")
        if pledges is not None:
            bad = 0
            targets: set[str] = set()
            for item in pledges:
                try:
                    pledge = Pledge.from_dict(item)
                    if pledge.pledged_at > \
                            self.now + MAX_PLEDGE_FUTURE_SKEW:
                        raise ValueError("pledge is dated in the future")
                except Exception:
                    bad += 1
                    continue
                if pledge.target in targets:
                    bad += 1
                targets.add(pledge.target)
            if bad:
                self.issue("state-file",
                           f"pledges.json holds {bad} malformed or "
                           f"duplicate pledge(s); the shelf refuses "
                           f"to start and repair never rewrites it",
                           "fix the file or restore a backup; "
                           "deleting it yourself means no pledge "
                           "binds this shelf")
        statements, _ = self.read_list("key_statements.json")
        if statements is not None:
            bad = 0
            for item in statements:
                try:
                    if not isinstance(item, dict):
                        raise ValueError("not an object")
                    statement = KeyStatement.from_dict(item)
                    if not statement.verify():
                        raise ValueError("signature does not verify")
                    if not statement.is_timely(self.now):
                        raise ValueError("statement is future-dated")
                except Exception:
                    bad += 1
            if bad:
                self.issue("state-file",
                           f"key_statements.json holds {bad} "
                           f"statement(s) that do not verify or are future-dated; the "
                           f"shelf refuses to start and repair "
                           f"never rewrites it",
                           "restore a backup; deleting the file "
                           "yourself means no curator is treated "
                           "as revoked or rotated until statements "
                           "arrive again from a source you choose "
                           "(a catalog bundle you import, or a sync "
                           "you run)")
        # follows.json is fail-closed in the loader too, but no
        # repair check read it at all: a shelf that refused to
        # open on a damaged follows file was told "nothing to
        # repair" (hidden clients on 0.40.15, tech F3). A null
        # file is named by read_list itself; here the entries.
        follows, _ = self.read_list("follows.json")
        if follows is not None:
            bad = 0
            for item in follows:
                try:
                    normalize_curator_key(item)
                except (ValueError, TypeError):
                    bad += 1
            if bad:
                self.issue("state-file",
                           f"follows.json holds {bad} entr"
                           f"{'y' if bad == 1 else 'ies'} that are "
                           f"not curator keys; the shelf refuses "
                           f"to start and repair never rewrites it",
                           "fix the file, restore a backup, or "
                           "delete it yourself (deleting it means "
                           "following nobody)")

    def note_derived_symlinks(self) -> None:
        for filename in _DERIVED:
            if (self.path / filename).is_symlink():
                self.skip(filename,
                          "is a symbolic link; repair never follows "
                          "symlinks and never touches derived or "
                          "personal state, so it was left alone")

    def note_derived_unreadable(self) -> None:
        # A derived file that no longer parses used to pass
        # through repair unnamed: doctor gave it a warning, but
        # repair said "nothing to repair" without ever mentioning
        # the file, so an operator comparing the two reports could
        # not tell whether repair had even seen it (hidden
        # clients on 0.40.11, tech F2). Repair still never touches
        # derived state -- but it names it, with why deleting it
        # is safe, in the same skipped list as the symlinks above.
        for filename in _DERIVED:
            if not filename.endswith(".json"):
                continue
            file = self.path / filename
            if file.is_symlink() or not os.path.lexists(file):
                continue
            try:
                if file.lstat().st_size > MAX_STATE_FILE_BYTES:
                    self.skip(
                        filename,
                        "is larger than any state file this shelf "
                        "writes, so its contents are not being "
                        "loaded; it is derived state, no book is "
                        "lost, repair never touches it, and "
                        + self._derived_way_back(filename))
                    continue
                data = read_state_json(file)
            except (OSError, ValueError):
                self.skip(
                    filename,
                    "is not readable JSON, so whatever it held is "
                    "not being loaded; it is derived state, no book "
                    "is lost, repair never touches it, and "
                    + self._derived_way_back(filename))
                continue
            if not isinstance(data, _DERIVED_SHAPES.get(filename,
                                                        dict)):
                # Parses cleanly, wrong shape (null included):
                # the file's own loader expects one JSON shape
                # and silently loads empty from anything else, so
                # the file's contents are not being loaded either
                # -- name it like the unreadable case (hidden
                # clients on 0.40.15, tech F4). The expected
                # shape is per file: reading.json holds a JSON
                # list and its loader loads exactly that, so a
                # healthy reading file is never named here
                # (hidden clients on 0.42.7, tech F9).
                shape = ("list" if _DERIVED_SHAPES.get(filename)
                         is list else "object")
                self.skip(
                    filename,
                    f"does not hold a JSON {shape}, so whatever "
                    "it held is not being loaded; it is derived "
                    "state, no book is lost, repair never touches "
                    "it, and deleting it is safe -- it is rebuilt "
                    "or restarted empty")

    # -- rewritable state files ----------------------------------------
    def plan_state_repair(self, filename: str, entries: list,
                          stamp, classify) -> list:
        """Classify each entry; plan a rewrite dropping only the
        bad ones. ``classify(item)`` returns None to keep, or the
        drop reason. Kept entries are the original parsed objects,
        so their content survives byte-equivalent. Returns the
        kept entries."""
        kept: list = []
        dropped: dict[str, int] = {}
        for item in entries:
            reason = classify(item)
            if reason is None:
                kept.append(item)
            else:
                dropped[reason] = dropped.get(reason, 0) + 1
        if dropped:
            self.report.state_files.append(StateFileRepair(
                filename=filename, kept=len(kept), dropped=dropped))
            self._rewrites[filename] = (kept, stamp)
        return kept

    def check_catalog_files(self) -> None:
        def classify_record(item):
            if not isinstance(item, dict):
                return "malformed"
            try:
                record = CatalogRecord.from_dict(item)
                if not record.validate():
                    return "malformed"
                if not record.verify():
                    return "invalid signature"
            except Exception:
                return "malformed"
            title = _printable(record.title)
            if title and record.work_id not in self.titles:
                self.titles[record.work_id] = title
            return None

        entries, stamp = self.read_list("records.json")
        if entries is not None:
            self.plan_state_repair("records.json", entries, stamp,
                                   classify_record)

        def classify_collection(item):
            if not isinstance(item, dict):
                return "malformed"
            try:
                collection = Collection.from_dict(item)
                if not collection.validate():
                    return "malformed"
                if not collection.verify():
                    return "invalid signature"
            except Exception:
                return "malformed"
            return None

        entries, stamp = self.read_list("collections.json")
        if entries is not None:
            self.plan_state_repair("collections.json", entries, stamp,
                                   classify_collection)

        def classify_peer(item):
            if not isinstance(item, dict):
                return "malformed"
            try:
                announcement = PeerAnnouncement.from_dict(item)
                if not announcement.validate():
                    return "malformed"
                if not announcement.verify():
                    return "invalid signature"
            except Exception:
                return "malformed"
            # Only truly expired announcements are dropped. A
            # future-dated one is refused by the shelf today but
            # may be a clock problem, not garbage; deleting it
            # would not be provably safe.
            if self.now >= announcement.expires_at:
                return "expired"
            return None

        entries, stamp = self.read_list("peers.json")
        if entries is not None:
            self.plan_state_repair("peers.json", entries, stamp,
                                   classify_peer)

        def classify_holder(item):
            if not isinstance(item, dict):
                return "malformed"
            try:
                statement = HolderStatement.from_dict(item)
                if not statement.validate():
                    return "malformed"
                if not statement.verify():
                    return "invalid signature"
            except Exception:
                return "malformed"
            if self.now >= statement.expires_at:
                return "expired"
            return None

        entries, stamp = self.read_list("holder_statements.json")
        if entries is not None:
            self.plan_state_repair("holder_statements.json", entries,
                                   stamp, classify_holder)

    def check_pinned(self) -> None:
        entries, stamp = self.read_list("pinned.json")
        if entries is None:
            return
        kept = self.plan_state_repair(
            "pinned.json", entries, stamp,
            lambda item: None if is_valid_work_id(item) else "malformed")
        # Valid pins stay pinned even with no manifest on the shelf:
        # that is reported below, never silently unpinned.
        self.pinned = {item for item in kept if is_valid_work_id(item)}

    # -- manifests (read-only here) --------------------------------------
    def check_notes(self) -> None:
        """Signed notes are read and named here, never rewritten:
        they are other curators' signed words, like manifests.
        Until now repair never read notes.json at all, so a file
        truncated to null or holding notes that no longer verify
        passed through a repair run unnamed (hidden clients on
        0.40.13, tech F3/F4)."""
        entries, _ = self.read_list("notes.json")
        if entries is None:
            return
        malformed = invalid = 0
        for item in entries:
            if not isinstance(item, dict):
                malformed += 1
                continue
            try:
                note = SignedNote.from_dict(item)
            except (TypeError, ValueError, AttributeError):
                malformed += 1
                continue
            try:
                verified = note.verify()
            except Exception:
                verified = False
            if not verified:
                invalid += 1
        if malformed or invalid:
            parts = []
            if malformed:
                parts.append(f"{malformed} malformed note(s) that "
                             f"cannot be read at all")
            if invalid:
                parts.append(f"{invalid} note(s) that no longer "
                             f"verify against their curator's "
                             f"signature")
            self.issue(
                "state-file",
                f"notes.json holds {'; '.join(parts)}; they are "
                f"not loaded or served, and repair never rewrites "
                f"signed notes",
                "restore notes.json from a safety copy (backup) "
                "from before the damage, or move it aside "
                "yourself and let the shelf start without the "
                "notes it held; no book is in this file")

    def check_manifests(self) -> None:
        for filename, target in (("manifests.json", self.manifests),
                                 ("pending.json", self.pending)):
            entries, _ = self.read_list(filename)
            if entries is None:
                # Absent is fine (a fresh shelf); present but
                # unusable was already reported, and then "orphan"
                # cannot be proven for any chunk.
                if (self.path / filename).exists() or \
                        (self.path / filename).is_symlink():
                    self.manifests_complete = False
                    if filename == "manifests.json":
                        self.manifests_file_unusable = True
                continue
            malformed = duplicates = 0
            for item in entries:
                try:
                    manifest = Manifest.from_dict(item)
                except (IntegrityError, TypeError, ValueError,
                        AttributeError):
                    malformed += 1
                    continue
                if manifest.work_id in target:
                    duplicates += 1
                target[manifest.work_id] = manifest
            if malformed:
                self.manifests_complete = False
                self.issue("manifests",
                           f"{filename} holds {malformed} malformed "
                           f"manifest(s); repair never edits "
                           f"manifests, and orphan chunks cannot "
                           f"be proven orphan while a manifest is "
                           f"unreadable, so orphan cleanup is "
                           f"skipped",
                           "restore the file from a safety copy "
                           "(backup) from before the damage, or add "
                           "the original files again in LIV, which "
                           "rebuilds a work's manifest from its own "
                           "bytes"
                           + (f"; {known_sync_clause(self.known)[0]}"
                              if known_sync_clause(self.known)[0]
                              else "; this shelf knows no other "
                                   "shelf to fetch them from"))
            if duplicates:
                self.skip(filename,
                          f"lists {duplicates} work(s) more than "
                          f"once; only the last entry is used and "
                          f"repair never edits manifests")
        both = set(self.manifests) & set(self.pending)
        if both:
            self.skip("pending.json",
                      f"{len(both)} work(s) are listed as both held "
                      f"and pending; the held manifest wins")
            for work_id in both:
                del self.pending[work_id]

    # -- chunks ----------------------------------------------------------
    def inventory_chunks(self) -> None:
        chunk_dir = self.path / "chunks"
        if chunk_dir.is_symlink():
            self.skip("chunks",
                      "is a symbolic link; repair never follows "
                      "symlinks, so no chunk was read or changed",
                      blocking=True)
            return
        if not chunk_dir.exists():
            return  # missing chunks are reported per work below
        if not chunk_dir.is_dir():
            self.issue("chunks",
                       "the chunks path exists but is not a directory",
                       "move it aside yourself and restore the "
                       "chunks directory from a safety copy "
                       "(backup); each work left incomplete names "
                       "its own real way back in doctor")
            return
        try:
            entries = list(chunk_dir.iterdir())
        except OSError as error:
            self.issue("chunks",
                       f"the chunks directory cannot be listed: "
                       f"{_printable(error)}",
                       "check permissions and the disk's health; "
                       "without it no held work can be served")
            return
        stray = 0
        for entry in entries:
            try:
                info = entry.lstat()
            except OSError:
                stray += 1
                continue
            if stat.S_ISLNK(info.st_mode):
                self.skip(f"chunks/{_printable(entry.name)}",
                          "is a symbolic link; repair never follows "
                          "symlinks, so it was not read or deleted",
                          blocking=is_hex(entry.name, 64))
                continue
            if not stat.S_ISREG(info.st_mode):
                if is_hex(entry.name, 64):
                    self.skip(f"chunks/{entry.name}",
                              "is not a regular file; repair "
                              "deletes only regular chunk files, "
                              "so it was left alone",
                              blocking=True)
                else:
                    stray += 1
                continue
            if is_hex(entry.name, 64):
                self.chunk_files[entry.name] = (info.st_size,
                                                info.st_mtime_ns)
            else:
                stray += 1
        if stray:
            self.skip("chunks",
                      f"{stray} file(s) in the chunks directory are "
                      f"not chunks and were left alone; repair "
                      f"never touches unknown files")

    def _hash_chunk(self, chunk_id: str, work_hasher=None):
        """Stream one chunk file; True when its bytes hash to its
        name, False when they do not, None when it cannot be read
        (unproven either way, so never deleted on that basis)."""
        chunk_hasher = hashlib.sha256()
        try:
            with open(self.path / "chunks" / chunk_id, "rb") as handle:
                while True:
                    block = handle.read(_HASH_BLOCK)
                    if not block:
                        break
                    chunk_hasher.update(block)
                    if work_hasher is not None:
                        work_hasher.update(block)
        except OSError as error:
            self.issue("chunks",
                       f"chunk {chunk_id} cannot be read "
                       f"({_printable(error)}); it was left alone",
                       "check permissions and the disk's health, "
                       "then run repair again")
            return None
        return chunk_hasher.hexdigest() == chunk_id

    def _work_label(self, work_id: str) -> str:
        title = self.titles.get(work_id)
        return f"{title!r} ({work_id})" if title else work_id

    def _work_way(self, work_id: str, **kwargs) -> str:
        return work_way_back(
            work_id, self.known, has_record=work_id in self.titles,
            title=self.titles.get(work_id, ""), **kwargs)[0]

    def check_chunks_and_works(self) -> None:
        # chunk ID -> {work_id: manifest} referencing it, and the
        # lengths those manifests imply for it.
        referenced: dict[str, dict[str, Manifest]] = {}
        expected: dict[str, set[int]] = {}
        for manifest in list(self.manifests.values()) + \
                list(self.pending.values()):
            for index, chunk_id in enumerate(manifest.chunk_ids):
                referenced.setdefault(chunk_id, {})[
                    manifest.work_id] = manifest
                expected.setdefault(chunk_id, set()).add(
                    manifest.expected_chunk_length(index))

        valid: dict[str, bool | None] = {}
        for chunk_id in sorted(self.chunk_files):
            valid[chunk_id] = self._hash_chunk(chunk_id)

        for chunk_id in sorted(self.chunk_files):
            size = self.chunk_files[chunk_id][0]
            works = referenced.get(chunk_id)
            if not works:
                if not self.manifests_complete:
                    continue  # orphanhood unprovable; already reported
                if valid[chunk_id] is None:
                    continue  # unreadable; already reported, left alone
                reason = "orphan"
                if valid[chunk_id] is False:
                    reason = "orphan and corrupt"
                self.report.orphan_chunks.append(ChunkRemoval(
                    chunk_id=chunk_id, size=size, reason=reason))
                continue
            if valid[chunk_id] is False:
                # Bytes that do not hash to the name are unusable
                # for every manifest, here or anywhere: deleting
                # them loses nothing and unblocks re-fetch.
                wrong_size = size not in expected.get(chunk_id, set())
                self.report.corrupt_chunks.append(ChunkRemoval(
                    chunk_id=chunk_id, size=size,
                    reason=("corrupt and wrong size" if wrong_size
                            else "corrupt"),
                    works=[{"work_id": work_id,
                            "title": self.titles.get(work_id, "")}
                           for work_id in sorted(works)],
                ))
            # A hash-valid chunk of a size one manifest does not
            # imply is intact data under a mismatched manifest:
            # kept, and the work is reported below.

        # Held works: what will still be wrong after repair?
        for work_id in sorted(self.manifests):
            manifest = self.manifests[work_id]
            missing = corrupt = wrong_size = unreadable = 0
            work_hasher = hashlib.sha256()
            assembled = True
            for index, chunk_id in enumerate(manifest.chunk_ids):
                if chunk_id not in self.chunk_files:
                    missing += 1
                    assembled = False
                    continue
                if valid.get(chunk_id) is None:
                    unreadable += 1
                    assembled = False
                    continue
                if valid.get(chunk_id) is False:
                    corrupt += 1
                    assembled = False
                    continue
                if self.chunk_files[chunk_id][0] != \
                        manifest.expected_chunk_length(index):
                    wrong_size += 1
                    assembled = False
                    continue
                # Feed the work hasher only on the all-intact path;
                # a second streaming pass is the price of knowing.
                self._hash_chunk(chunk_id, work_hasher)
            pinned_note = " This work is pinned here." \
                if work_id in self.pinned else ""
            if missing or corrupt or unreadable:
                parts = []
                if missing:
                    parts.append(f"{missing} chunk(s) missing")
                if corrupt:
                    parts.append(
                        f"{corrupt} corrupt chunk(s) (repair "
                        f"deletes them; they stay missing until a "
                        f"real source brings them back)")
                if unreadable:
                    parts.append(f"{unreadable} chunk(s) unreadable")
                if wrong_size:
                    parts.append(
                        f"{wrong_size} intact chunk(s) not the size "
                        f"this manifest implies (kept)")
                self.issue(
                    "works",
                    f"{self._work_label(work_id)} cannot be "
                    f"assembled: {', '.join(parts)} of "
                    f"{manifest.chunk_count}.{pinned_note} Repair "
                    f"cannot recover lost bytes.",
                    "the manifest, pin, and catalog record stay, so "
                    "exactly what is missing stays known; "
                    + self._work_way(work_id),
                )
            elif wrong_size:
                self.issue(
                    "works",
                    f"{self._work_label(work_id)}: {wrong_size} "
                    f"chunk(s) are intact (they hash to their "
                    f"name) but not the size this manifest implies, "
                    f"so the manifest does not describe this copy "
                    f"and the chunks were kept.{pinned_note}",
                    "the map of blocks does not describe this "
                    "copy; " + self._work_way(work_id),
                )
            elif assembled and \
                    f"cl1-{work_hasher.hexdigest()}" != work_id:
                self.issue(
                    "works",
                    f"{self._work_label(work_id)}: every chunk is "
                    f"present and intact, but together they do not "
                    f"hash to the work ID — the manifest does not "
                    f"describe this work, and repair never edits "
                    f"manifests.{pinned_note}",
                    "the map of blocks does not describe this "
                    "book; " + self._work_way(work_id),
                )

        # When manifests.json itself is unusable, every pinned
        # work would echo the same root cause as its own issue —
        # one damaged file counted as many problems (hidden
        # clients on 0.42.1, tech (b): the plain text said "2
        # problem(s)" for the single null file). The file-level
        # report above already names it and its remedy; the
        # per-work echoes are suppressed, not the problem.
        if not self.manifests_file_unusable:
            for work_id in sorted(self.pinned - set(self.manifests)
                                  - set(self.pending)):
                self.issue(
                    "works",
                    f"{self._work_label(work_id)} is pinned here but "
                    f"has no manifest on this shelf, so nothing of it "
                    f"is held; repair keeps the pin rather than "
                    f"silently unpinning",
                    self._work_way(work_id, unpin=True),
                )

    # -- applying --------------------------------------------------------
    def apply_state_rewrites(self) -> None:
        for repair in self.report.state_files:
            kept, stamp = self._rewrites[repair.filename]
            file = self.path / repair.filename
            try:
                info = file.lstat()
                if stat.S_ISLNK(info.st_mode) or \
                        (info.st_size, info.st_mtime_ns) != stamp:
                    raise OSError("file changed during repair")
                payload = json.dumps(kept, ensure_ascii=False,
                                     indent=1)
                handle, temp_name = tempfile.mkstemp(
                    dir=self.path, prefix=repair.filename + ".",
                    suffix=".tmp")
                try:
                    with os.fdopen(handle, "w", encoding="utf-8") as tmp:
                        tmp.write(payload)
                        tmp.flush()
                        os.fsync(tmp.fileno())
                    os.chmod(temp_name, stat.S_IMODE(info.st_mode))
                    os.replace(temp_name, file)
                except BaseException:
                    try:
                        os.unlink(temp_name)
                    except OSError:
                        pass
                    raise
            except OSError as error:
                self.issue("state-file",
                           f"{repair.filename} could not be "
                           f"rewritten ({_printable(error)}); it "
                           f"was left as it was",
                           "check permissions and free disk space, "
                           "then run repair --apply again")
                continue
            repair.done = True

    def apply_chunk_removals(self) -> None:
        for removal in self.report.orphan_chunks + \
                self.report.corrupt_chunks:
            file = self.path / "chunks" / removal.chunk_id
            try:
                info = file.lstat()
                if stat.S_ISLNK(info.st_mode) or \
                        not stat.S_ISREG(info.st_mode):
                    raise OSError("no longer a regular file")
                if (info.st_size, info.st_mtime_ns) != \
                        self.chunk_files[removal.chunk_id]:
                    raise OSError("file changed during repair")
                file.unlink()
            except OSError as error:
                self.issue("chunks",
                           f"chunk {removal.chunk_id} could not be "
                           f"deleted ({_printable(error)}); it was "
                           f"left in place",
                           "check permissions and the disk's "
                           "health, then run repair --apply again")
                continue
            removal.done = True

    def run(self) -> RepairReport:
        if not self.path.is_dir():
            self.report.shelf_missing = True
            self.issue("shelf",
                       f"no shelf directory at {self.path}",
                       "check --data; repair works on an existing "
                       "shelf and never creates one")
            return self.report
        try:
            self.check_keys()
            self.check_fail_closed_files()
            self.note_derived_symlinks()
            self.note_derived_unreadable()
            self.check_catalog_files()
            self.check_pinned()
            self.check_manifests()
            self.check_notes()
            self.inventory_chunks()
            self.check_chunks_and_works()
            if self.apply:
                self.apply_state_rewrites()
                self.apply_chunk_removals()
        except Exception as error:  # repair must report, not crash
            self.issue("repair",
                       f"repair itself hit an unexpected error "
                       f"({type(error).__name__}: "
                       f"{_printable(error)}); the report may be "
                       f"incomplete and some repairs may already "
                       f"have been applied",
                       "run doctor to see the shelf as it now is, "
                       "keep a backup of it, and report the error")
        return self.report


def repair_shelf(path: str | Path, apply: bool = False,
                 now: int | None = None) -> RepairReport:
    """Plan (and with ``apply=True``, perform) safe repairs on the
    shelf at ``path``, directly on disk and never by loading a
    node. Dry run by default and changes nothing. ``now`` overrides
    the clock for expiry decisions (tests)."""
    return _Repair(Path(path), apply,
                   int(time.time()) if now is None else now).run()


def _drop_phrase(dropped: dict) -> str:
    labels = {
        "malformed": "malformed",
        "invalid signature": "with an invalid signature",
        "expired": "expired",
    }
    return ", ".join(
        f"{count} {labels.get(reason, reason)}"
        for reason, count in sorted(dropped.items()))


def format_repair_report(report: RepairReport) -> str:
    """Plain-language rendering for the terminal. All untrusted
    strings were sanitized when the report was built."""
    mode = "apply" if report.apply else "dry run; nothing was changed"
    lines = [f"Repair of {report.data_dir} ({mode})"]
    if report.actions and not report.apply:
        lines.append(
            "Run `backup` first and keep the archive somewhere "
            "safe — repair creates no backup of its own — then "
            "re-run with --apply, run `doctor` afterwards, and "
            "bring any work repair leaves incomplete back by the "
            "real way doctor names for it (its record page, the "
            "original file, or a safety copy).")
    if report.orphan_chunks:
        total = sum(c.size for c in report.orphan_chunks)
        verb = ("Deleted" if all(c.done for c in report.orphan_chunks)
                else "Would delete") if report.apply else "Would delete"
        lines.append(
            f"{verb} {len(report.orphan_chunks)} orphan chunk(s) "
            f"({total} bytes) no held or pending manifest references:")
        for chunk in report.orphan_chunks[:MAX_EXAMPLES]:
            lines.append(f"  chunks/{chunk.chunk_id} "
                         f"({chunk.size} bytes, {chunk.reason})")
        if len(report.orphan_chunks) > MAX_EXAMPLES:
            lines.append(f"  and {len(report.orphan_chunks) - MAX_EXAMPLES} more")
    if report.corrupt_chunks:
        verb = ("Deleted" if all(c.done for c in report.corrupt_chunks)
                else "Would delete") if report.apply else "Would delete"
        lines.append(
            f"{verb} {len(report.corrupt_chunks)} corrupt chunk(s) "
            f"whose bytes do not hash to their name (already "
            f"unusable; manifest, pin, and catalog record stay, so "
            f"the work's real way back knows what is missing):")
        for chunk in report.corrupt_chunks[:MAX_EXAMPLES]:
            works = ", ".join(
                f"{work['title']!r} ({work['work_id']})"
                if work["title"] else work["work_id"]
                for work in chunk.works)
            lines.append(f"  chunks/{chunk.chunk_id} "
                         f"({chunk.size} bytes, {chunk.reason})"
                         f" — affects {works}")
        if len(report.corrupt_chunks) > MAX_EXAMPLES:
            lines.append(f"  and {len(report.corrupt_chunks) - MAX_EXAMPLES} more")
    for state in report.state_files:
        verb = ("Rewrote" if state.done else "Would rewrite") \
            if report.apply else "Would rewrite"
        lines.append(
            f"{verb} {state.filename}: drop "
            f"{_drop_phrase(state.dropped)} "
            f"entr{'y' if state.dropped_total == 1 else 'ies'}, "
            f"keep {state.kept}.")
    for item in report.skipped:
        lines.append(f"Skipped {item.path}: {item.reason}.")
    for issue in report.unrepairable:
        lines.append(f"Cannot repair [{issue.check}] {issue.message}")
        lines.append(f"  remedy: {issue.remedy}")
    if not report.actions and not report.unrepairable \
            and not report.skipped:
        lines.append(
            "Nothing to repair: no orphan or corrupt chunks and no "
            "malformed state entries found. (Run `doctor` for the "
            "full audit; repair only fixes the safe subset.)")
    elif report.apply:
        done = sum(1 for c in report.orphan_chunks + report.corrupt_chunks
                   if c.done) + sum(1 for s in report.state_files if s.done)
        lines.append(
            f"Result: {done} of {report.actions} repair(s) applied, "
            f"{report.unfixable_count} problem(s) repair cannot "
            f"fix. Run `doctor` now to audit the shelf as it "
            f"stands, and bring any work left incomplete back by "
            f"the real way doctor names for it.")
    else:
        lines.append(
            f"Result: {report.actions} repair(s) planned, "
            f"{report.unfixable_count} problem(s) repair cannot "
            f"fix. Nothing was changed.")
    return "\n".join(lines)
