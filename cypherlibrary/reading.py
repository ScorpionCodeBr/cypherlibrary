"""Reading progress and bookmarks: the reader's own local state.

A shelf a person actually reads from remembers where they stopped.
This state is *personal and local only*: it is never signed, never
synced, never gossiped, and never leaves the machine — what someone
reads, and how far they got, is nobody else's business. It lives in
``reading.json`` beside the node's other state (in memory when the
node is), keyed by work ID, so it survives restarts and follows the
work across editions' records only in the sense that each edition is
its own work with its own progress.

Entries are deliberately small and bounded: a status
(``want`` / ``reading`` / ``finished``), a percentage, and a short
bookmark note ("chapter 12", "page 340"). The note is the reader's
own text, but it is still escaped when rendered — local state is not
a reason to trust markup. A corrupt file or entry never crashes the
reader and never touches the catalog: bad entries are skipped, and
the worst case is losing bookmarks, not books.

The file can still arrive from elsewhere — a restored backup, a
copied shelf — so loading treats it as hostile input: the file is
size-capped before parsing, deeply nested JSON is refused rather
than crashing the reader, entries must carry exactly the fields
this module writes with a status and percentage that agree (the
same consistency ``set`` enforces), a timestamp far in the future
is refused so one planted entry cannot pin itself to the top of
"Continue reading" forever, and of duplicate entries for one work
the newest wins. Saving writes through an exclusively created
temporary file (mode 0600 — what someone reads is private) and
renames it over ``reading.json``, so a planted symlink at a
predictable temporary name is never followed and the saved file
is never a symlink to somewhere else; if saving fails, the
in-memory state rolls back to match what is still on disk.

A damaged file is announced, never quietly started over
(hidden clients, 2026-12-18: ``reading.json`` cut in half opened
as zero progress with no word said, and the next save overwrote
the complete records the present half still held -- the one
measured way LIV destroyed a reader's memory). A file that is
there but cannot be read whole -- truncated, rotten, not the
list this module writes, oversized, a symlink or a FIFO planted
at the name -- is moved aside untouched under a dated
``reading.json.damaged-...`` name before anything is written,
the complete records before the damage come back only when each
one passes the same validation a healthy file passes (nothing
is guessed or invented; the unread rest is said to be unknown,
not counted), and the window carries the notice: what came
back, what could not, where the original stands. Books are
never touched by any of it. At most ``MAX_QUARANTINES`` damaged
originals are kept: at the cap nothing is deleted to make room
-- the damaged file stays exactly where it is, saving new
progress refuses rather than overwrite it, and the notice says
what to move. The same refusal holds when the file cannot be
moved aside at all. Honest limits: records after the damage
stay in the kept original rather than being resynchronised out
of rotten bytes, the notice is the opening session's (the dated
original itself stays), and a safety copy carries the healthy
``reading.json``, not the damaged originals beside it.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from .sharedstate import LockedDict
from .statefile import loads_bounded_json, read_state_bytes
from .work import is_valid_work_id

STATUSES = ("want", "reading", "finished")
MAX_NOTE_LENGTH = 500
MAX_ENTRIES = 10_000
# A full file of maximum-length notes is well under this; anything
# larger was not written by this module and is refused unread.
MAX_FILE_BYTES = 32 * 1024 * 1024
# Entries scanned on load: more than MAX_ENTRIES so a file padded
# with junk entries cannot crowd the real bookmarks out of the
# scan, still bounded so parsing work stays finite.
MAX_SCANNED_ENTRIES = 100_000
# How far ahead of this machine's clock an entry may claim to be
# from (clock skew between machines sharing a shelf), mirroring
# the key-statement allowance.
MAX_FUTURE_SKEW_SECONDS = 24 * 60 * 60
FILENAME = "reading.json"
# A damaged original, kept beside the shelf state under a dated
# name a person can find, never overwritten. The cap is on how
# many are kept, never a rotation: at the cap the new damage is
# left in place and saving refuses (see ReadingState._recover),
# because deleting the oldest reader's memory to make room for
# the newest is still deleting it.
QUARANTINE_PREFIX = "reading.json.damaged-"
MAX_QUARANTINES = 5
_FIELDS = frozenset({"work_id", "status", "percent", "note", "updated",
                     "place", "place_label", "part", "part_total"})
# The reading part a long book was saved from, and how many parts
# that showing had. The total rides along so a showing split
# differently one day is never trusted as the same numbering.
MAX_PARTS = 100_000
# A marked place is an anchor this reader generated, never free
# text: it lands in hrefs and ids, so its shape is the check. An
# EPUB chapter (``titulo-``), a reading place put through a TXT,
# MD, or PDF (``ponto-``), a PDF's own page (``page-``), or a
# Markdown heading's own generated slug (``md-``, letters, digits,
# and hyphens only, however hostile the heading's words were).
_PLACE = re.compile(
    r"(?:titulo|ponto|page)-[0-9]{1,6}|md-[a-z0-9-]{1,100}")
MAX_PLACE_LABEL = 200


@dataclass
class ReadingEntry:
    work_id: str
    status: str = "reading"
    percent: int = 0
    note: str = ""
    updated: int = 0
    place: str = ""
    place_label: str = ""
    # 0 means no part was ever saved (every entry written before
    # parts existed, and every save from a record page): the
    # reader then falls back to the percent, said as approximate.
    part: int = 0
    part_total: int = 0

    def to_dict(self) -> dict:
        return {
            "work_id": self.work_id,
            "status": self.status,
            "percent": self.percent,
            "note": self.note,
            "updated": self.updated,
            **({"place": self.place,
                "place_label": self.place_label} if self.place else {}),
            **({"part": self.part,
                "part_total": self.part_total} if self.part else {}),
        }

    @classmethod
    def from_dict(cls, data: object) -> "ReadingEntry | None":
        """Parse one persisted entry, or None if it is not sane."""
        if not isinstance(data, dict) or not set(data) <= _FIELDS:
            return None
        work_id = data.get("work_id")
        status = data.get("status")
        percent = data.get("percent")
        note = data.get("note", "")
        updated = data.get("updated", 0)
        if not is_valid_work_id(work_id) or status not in STATUSES:
            return None
        if not isinstance(percent, int) or isinstance(percent, bool) \
                or not 0 <= percent <= 100:
            return None
        if not isinstance(note, str) or len(note) > MAX_NOTE_LENGTH:
            return None
        if not isinstance(updated, int) or isinstance(updated, bool) \
                or updated < 0 \
                or updated > time.time() + MAX_FUTURE_SKEW_SECONDS:
            return None
        # The consistency set() enforces, checked on the way in too:
        # finished means 100%, 100% means finished, and any progress
        # on a want-to-read work means it is being read. A file
        # claiming otherwise was not written by set().
        if (status == "finished") != (percent == 100):
            return None
        if status == "want" and percent > 0:
            return None
        place = data.get("place", "")
        label = data.get("place_label", "")
        if not isinstance(place, str) or not isinstance(label, str) \
                or len(label) > MAX_PLACE_LABEL \
                or (place and not _PLACE.fullmatch(place)) \
                or (label and not place) or (place and status != "reading"):
            return None
        part = data.get("part", 0)
        part_total = data.get("part_total", 0)
        if not _sane_part(part, part_total) \
                or (part and status != "reading"):
            return None
        return cls(work_id, status, percent, _clean_note(note), updated,
                   place, _clean_note(label)[:MAX_PLACE_LABEL],
                   part, part_total)


def _sane_part(part: object, part_total: object) -> bool:
    """Both absent (0, 0), or a real part of a real total."""
    if not isinstance(part, int) or isinstance(part, bool) \
            or not isinstance(part_total, int) \
            or isinstance(part_total, bool):
        return False
    return (part == 0 and part_total == 0) or \
        1 <= part <= part_total <= MAX_PARTS


def _clean_note(note: str) -> str:
    cleaned = "".join(ch if ch.isprintable() else " " for ch in note)
    return " ".join(cleaned.split())[:MAX_NOTE_LENGTH].strip()


# Compiled, not a character loop: a hostile comma flood is
# skipped at regex speed, measured seconds faster than by hand.
_SALVAGE_SPACE = re.compile(r"[ \t\r\n]*")
_SALVAGE_GAP = re.compile(r"[ \t\r\n,]*")


def _salvage_records(raw: bytes) -> tuple[list, bool]:
    """(complete records before the damage, part unread).

    The file this module writes is one JSON list, so a cut or
    rotten one is read the way it was written: record by record
    from the start, each decoded whole or not at all, stopping
    at the first bytes that do not decode. Nothing after the
    damage is resynchronised out of rotten bytes -- a record
    found by guessing where it starts is a guess, and the kept
    original still holds it -- and every record returned still
    faces ``ReadingEntry.from_dict``, so a complete-looking
    record claiming 9999% or a far-future day is refused exactly
    as in a healthy file. Work is linear in the file: the
    position only moves forward, one decode fails at most once,
    and the scan is capped like a healthy load. A character cut
    in half at the end (or a rotten byte) ends the readable
    prefix there, never the whole file.
    """
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        text = raw[:error.start].decode("utf-8", "ignore")
        cut = True
    else:
        cut = False
    text = text.lstrip("\ufeff")
    pos = _SALVAGE_SPACE.match(text).end()
    if pos >= len(text) or text[pos] != "[":
        return [], True
    pos += 1
    decoder = json.JSONDecoder()
    items: list = []
    while len(items) < MAX_SCANNED_ENTRIES:
        pos = _SALVAGE_GAP.match(text, pos).end()
        if pos >= len(text):
            return items, True  # the list never closed: cut
        if text[pos] == "]":
            rest = text[pos + 1:].strip()
            return items, cut or bool(rest)
        try:
            item, pos = decoder.raw_decode(text, pos)
        except (ValueError, RecursionError):
            return items, True
        items.append(item)
    return items, True


@dataclass
class ReadingRecovery:
    """What one damaged ``reading.json`` cost and gave back.

    The window's notice is written from this alone, so every
    number in it is measured: ``recovered`` works whose complete
    record passed validation, ``refused`` complete records that
    did not (or did not fit), ``unread`` whether part of the
    file could not be read at all -- its contents are unknown,
    never estimated. ``quarantine`` is the kept original's name,
    or empty when it could not be moved aside, with ``blocked``
    naming why (``"cap"`` / ``"move"``) and saving refused for
    as long as the damaged file stands at the live name.
    """

    recovered: int = 0
    refused: int = 0
    unread: bool = True
    quarantine: str = ""
    blocked: str = ""
    kept: int = 0
    persisted: bool = False


class ReadingState:
    """Progress/bookmarks for one shelf, persisted when it has a home."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else None
        # Locked: a progress POST mutates it while the home page
        # lists continue-reading on another thread.
        self.entries: dict[str, ReadingEntry] = LockedDict()
        # Set only when a file was there and damaged: absence is
        # a new shelf, a healthy file is silence, damage is a
        # notice the window must carry.
        self.recovery: ReadingRecovery | None = None
        if self.path:
            self._load()

    def _file(self) -> Path:
        assert self.path is not None
        return self.path / FILENAME

    def _load(self) -> None:
        try:
            # Shared bounded reader: a symlink planted at
            # reading.json is refused unfollowed (what someone
            # reads is private state, not whatever a link names),
            # and a FIFO swap cannot hang the load. The bytes,
            # not only the parse, because a damaged file is
            # salvaged from what is really there.
            raw = read_state_bytes(self._file(), MAX_FILE_BYTES)
        except FileNotFoundError:
            return  # no file yet: a new shelf, nothing lost
        except (OSError, ValueError):
            # There, but not readable as this shelf's state:
            # oversized, a symlink, not a regular file, or the
            # disk refused it. Nothing is read out of it, and it
            # is still kept aside before any save can land.
            self._recover([], unread=True)
            return
        try:
            data = loads_bounded_json(raw)
        except (UnicodeDecodeError, ValueError):
            items, unread = _salvage_records(raw)
            self._recover(items, unread=unread)
            return
        if not isinstance(data, list):
            self._recover([], unread=True)
            return
        self._ingest(data[:MAX_SCANNED_ENTRIES])

    def _ingest(self, items: list) -> int:
        """Validated records in; how many complete ones refused."""
        refused = 0
        for item in items:
            entry = ReadingEntry.from_dict(item)
            if entry is None:
                refused += 1
                continue
            held = self.entries.get(entry.work_id)
            if held is not None:
                # Duplicates: the newest wins, an older copy later
                # in the file never rolls progress back.
                if entry.updated > held.updated:
                    self.entries[entry.work_id] = entry
            elif len(self.entries) < MAX_ENTRIES:
                self.entries[entry.work_id] = entry
            else:
                refused += 1
        return refused

    def _recover(self, items: list, unread: bool) -> None:
        """Keep the damaged original, bring back what proved out.

        Order is the whole point: the original moves aside
        untouched *before* the recovered records are written to
        the live name, so no save -- this one or the reader's
        next -- can overwrite what the damage left. When it
        cannot move (the kept copies are at their cap, or the
        folder refuses), it stays exactly where it is and
        ``_save`` refuses for as long as it stands there; the
        recovered records are still shown this session, never
        claimed as saved.
        """
        refused = self._ingest(items[:MAX_SCANNED_ENTRIES])
        quarantine, blocked, kept = self._quarantine()
        recovery = ReadingRecovery(
            recovered=len(self.entries), refused=refused,
            unread=unread, quarantine=quarantine,
            blocked=blocked, kept=kept)
        self.recovery = recovery
        if not blocked:
            try:
                # Written back now, not at the next save: closing
                # the window without touching a book must not
                # lose what just came back a second time.
                self._save()
                recovery.persisted = True
            except OSError:
                pass  # here this session; the notice says so

    def _quarantine(self) -> tuple[str, str, int]:
        """(kept name, blocked reason, copies already kept).

        A rename inside the shelf folder, so the bytes are the
        original's own -- a symlink or FIFO at the name moves as
        itself, never followed -- under a dated name that is
        never an existing file's.
        """
        assert self.path is not None
        try:
            kept = sum(1 for item in self.path.iterdir()
                       if item.name.startswith(QUARANTINE_PREFIX))
        except OSError:
            return "", "move", 0
        if kept >= MAX_QUARANTINES:
            return "", "cap", kept
        stamp = time.strftime("%Y%m%d-%H%M%S")
        for suffix in ("", *(f"-{n}" for n in range(2, 100))):
            name = f"{QUARANTINE_PREFIX}{stamp}{suffix}"
            if not os.path.lexists(self.path / name):
                break
        else:
            return "", "move", kept
        try:
            os.rename(self._file(), self.path / name)
        except OSError:
            return "", "move", kept
        kept_file = self.path / name
        if kept_file.is_file() and not kept_file.is_symlink():
            try:
                # What someone reads stays private in quarantine
                # too, whatever permissions a copied shelf brought.
                os.chmod(kept_file, 0o600)
            except OSError:
                pass
        return name, "", kept

    def _save(self) -> None:
        if not self.path:
            return
        if self.recovery is not None and self.recovery.blocked:
            if os.path.lexists(self._file()):
                # The damaged original still stands at the live
                # name because it could not be kept aside:
                # overwriting it is the measured failure this
                # recovery exists to end, so saving refuses and
                # the window's notice says what to move.
                raise OSError(
                    "the damaged reading.json could not be kept "
                    "aside, so new progress is not saved over it")
            self.recovery.blocked = ""  # moved by hand: free again
        self.path.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            [e.to_dict() for e in self.entries.values()],
            ensure_ascii=False, indent=1,
        )
        # Write-then-replace so a crash mid-save cannot truncate the
        # only copy of the reader's place in every book. The
        # temporary file is created exclusively (mkstemp, mode 0600)
        # under an unpredictable name: a symlink planted at a fixed
        # temporary name must not redirect the write onto another
        # file, and what someone reads stays private.
        handle, tmp = tempfile.mkstemp(
            dir=self.path, prefix=".reading-", suffix=".tmp")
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

    def get(self, work_id: str) -> ReadingEntry | None:
        return self.entries.get(work_id)

    def set(self, work_id: str, status: str, percent: int,
            note: str = "", place: str = "",
            place_label: str = "", part: int = 0,
            part_total: int = 0) -> ReadingEntry:
        """Record progress. Raises ValueError on anything out of bounds.

        Status and percent are kept consistent: finishing means 100%,
        reaching 100% means finished, and any progress on a
        want-to-read work means it is being read.
        """
        if not is_valid_work_id(work_id):
            raise ValueError(f"not a work ID: {work_id!r}")
        if status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        if not isinstance(percent, int) or isinstance(percent, bool) \
                or not 0 <= percent <= 100:
            raise ValueError("percent must be an integer from 0 to 100")
        if not isinstance(note, str):
            raise ValueError("note must be text")
        if work_id not in self.entries and len(self.entries) >= MAX_ENTRIES:
            raise ValueError(f"reading state is full ({MAX_ENTRIES} works)")
        if status == "finished":
            percent = 100
        elif percent == 100:
            status = "finished"
        elif percent > 0 and status == "want":
            status = "reading"
        if place and not _PLACE.fullmatch(place):
            raise ValueError("not an index anchor")
        if not _sane_part(part, part_total):
            raise ValueError("not a reading part")
        if status != "reading":
            place = place_label = ""
            part = part_total = 0
        entry = ReadingEntry(
            work_id=work_id, status=status, percent=percent,
            note=_clean_note(note), updated=int(time.time()),
            place=place,
            place_label=_clean_note(place_label)[:MAX_PLACE_LABEL]
            if place else "",
            part=part, part_total=part_total,
        )
        previous = self.entries.get(work_id)
        self.entries[work_id] = entry
        try:
            self._save()
        except BaseException:
            # Disk still holds the old state; memory must not claim
            # progress a restart would silently lose.
            if previous is None:
                del self.entries[work_id]
            else:
                self.entries[work_id] = previous
            raise
        return entry

    def clear(self, work_id: str) -> bool:
        """Forget one work's progress. True if there was any."""
        previous = self.entries.pop(work_id, None)
        if previous is None:
            return False
        try:
            self._save()
        except BaseException:
            self.entries[work_id] = previous
            raise
        return True

    def by_status(self, status: str) -> list[ReadingEntry]:
        """Entries with one status, most recently touched first."""
        return sorted(
            (e for e in self.entries.values() if e.status == status),
            key=lambda e: e.updated, reverse=True,
        )
