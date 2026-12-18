"""Restoring a safety copy from the window, without a terminal.

The backup engine (:mod:`cypherlibrary.backup`) already treats an
archive as hostile input and restores it, verified file by file,
into a fresh directory only. What was missing was everything
around it for the person who installed LIV as software: picking
the file in the window, seeing honestly what is inside before
anything is applied, confirming explicitly, and ending with the
restored shelf being the shelf the icon opens -- not a folder
beside it that only a terminal flag can name.

This module is that surround, kept out of the reader so the rules
are testable without sockets:

* The upload streams to disk under a declared cap, never whole in
  memory (a shelf can be gigabytes; the book-upload cap would
  refuse most real copies). The form token is the first part of
  the form and is checked before one byte of the file is written,
  so another website posting at 127.0.0.1 cannot even spend the
  disk, let alone restore anything.
* The preview is not a reading of the archive's own claims. The
  copy is really restored -- every check ``restore_backup``
  makes, traversal, zip bombs, cut-copy salvage, quarantine and
  all -- into a staging folder beside the shelf, and the staged
  shelf is really opened (node, reading progress, drafts,
  display, and any key file parsed) before a single count is
  shown. A copy whose hashes agree with each other but whose
  state no shelf can open is refused here, while the current
  shelf is still untouched. Nothing is applied by previewing.
* Applying is a swap of whole folders on one filesystem, never
  an overwrite and never a merge: the current shelf is renamed
  aside under a plain dated name, the verified staging folder is
  renamed into the shelf's own path, and any failure on the way
  puts the current shelf back before reporting. The shelf that
  was open stays on disk, whole and named on screen, until the
  person deletes it themselves -- restoring the wrong copy is
  recoverable, not final.

Honest limits. The staging folder and the kept-aside shelf both
live beside the shelf, so a restore needs room for the copy again
on that disk, and a shelf whose parent folder cannot be written
cannot be restored from the window (the terminal path, into a
folder of one's own choosing, still can). A process killed
between preview and confirmation can leave the staging folder
beside the shelf; its key and personal files keep the owner-only
modes the restore gave them, its name says what it is, and the
next preview in a running window removes the one it replaces.
The archive is still not encrypted and still not signed: the
preview proves internal consistency and that the shelf opens,
never whose shelf it was. Network settings are not in a copy at
all, so a restored shelf starts with the network off, always.
"""

from __future__ import annotations

import os
import re
import secrets
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from .backup import BackupError, RestoreReport, restore_backup

# The archive a window restore accepts, streamed to disk. Generous
# -- a real shelf with its books is the point, and the restore
# engine's own caps bound what the archive may expand into -- but
# declared, so the page can say the number and a runaway or hostile
# upload stops at it instead of at the disk. A larger copy still
# restores by the terminal commands the page keeps.
MAX_WINDOW_RESTORE_BYTES = 16 * 1024**3
# How long a previewed copy waits for its confirmation. Long enough
# to read the page and think; after it, the staging folder (which
# may hold a private key) is removed rather than kept forever.
PENDING_RESTORE_SECONDS = 3600
_BLOCK = 1024 * 1024
_MAX_PART_HEAD = 8192


class RestoreUploadError(ValueError):
    """The uploaded form is not the restore form, or is too large."""


class RestoreTokenError(RestoreUploadError):
    """The form token did not match; nothing was written."""


@dataclass
class PendingRestore:
    """One previewed copy: verified, opened, not yet applied."""

    name: str                 # one-time name the confirm form carries
    staging: Path             # verified shelf beside the current one
    archive_name: str         # what the person picked, display only
    report: RestoreReport
    catalog_works: int
    collections: int
    drafts: int
    saved_places: int
    has_curator_key: bool
    has_node_key: bool
    created: float            # monotonic, for the expiry above


class _Limited:
    """Reads at most the declared body, counting every byte."""

    def __init__(self, stream, length: int) -> None:
        self._stream = stream
        self.left = length

    def read(self, size: int) -> bytes:
        if self.left <= 0:
            return b""
        data = self._stream.read(min(size, self.left))
        self.left -= len(data)
        return data

    def readline(self, limit: int) -> bytes:
        if self.left <= 0:
            return b""
        data = self._stream.readline(min(limit, self.left))
        self.left -= len(data)
        return data


def _part_head(body: _Limited, boundary: bytes) -> str:
    """One part's headers, after its boundary line, bounded."""
    line = body.readline(_MAX_PART_HEAD)
    if line.rstrip(b"\r\n") != b"--" + boundary:
        raise RestoreUploadError("that upload did not arrive as a form")
    head = b""
    while True:
        line = body.readline(_MAX_PART_HEAD)
        if line in (b"\r\n", b"\n"):
            return head.decode("utf-8", "replace")
        if not line or len(head) + len(line) > _MAX_PART_HEAD:
            raise RestoreUploadError(
                "that upload did not arrive as a form")
        head += line


def stream_restore_archive(stream, length: int, content_type: str,
                           dest: Path, token_ok) -> str:
    """The restore form's file, streamed to ``dest`` (owner-only).

    The form this reader mints is exact: the token first, then one
    file. Anything else is refused rather than interpreted, the
    token is checked before the file is opened, and the file stops
    at :data:`MAX_WINDOW_RESTORE_BYTES` however much the body
    declares. Returns the picked file's name, for display only --
    it is never a path. A failure leaves no file behind.
    """
    match = re.search(
        r'boundary=(?:"([^"]{1,200})"|([^;\s]{1,200}))',
        content_type or "")
    if not match or length < 0:
        raise RestoreUploadError("that upload did not arrive as a form")
    boundary = (match.group(1) or match.group(2)).encode(
        "utf-8", "replace")
    body = _Limited(stream, length)
    head = _part_head(body, boundary)
    if 'name="token"' not in head or "filename=" in head:
        raise RestoreUploadError("that upload did not arrive as a form")
    line = body.readline(_MAX_PART_HEAD)
    if not line.endswith(b"\n"):
        raise RestoreUploadError("that upload did not arrive as a form")
    if not token_ok(line.rstrip(b"\r\n").decode("utf-8", "replace")):
        raise RestoreTokenError("the form token did not match")
    head = _part_head(body, boundary)
    name_match = re.search(r'name="copy"; filename="([^"]*)"', head)
    if name_match is None:
        raise RestoreUploadError("choose the safety copy file first")
    archive_name = "".join(
        char for char in name_match.group(1)[-512:]
        if char.isprintable()).strip()
    if not archive_name:
        raise RestoreUploadError("choose the safety copy file first")
    # The payload ends at CRLF + boundary; keep a tail unflushed so
    # a marker split across reads is still seen whole, and never
    # write a byte of the form's own framing into the archive.
    marker = b"\r\n--" + boundary
    written = 0
    tail = b""
    descriptor = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                         0o600)
    try:
        with os.fdopen(descriptor, "wb") as out:
            while True:
                chunk = body.read(_BLOCK)
                if not chunk:
                    raise RestoreUploadError(
                        "the upload ended before the file did; "
                        "nothing was restored")
                tail += chunk
                at = tail.find(marker)
                if at >= 0:
                    tail = tail[:at]
                    written += len(tail)
                    if written > MAX_WINDOW_RESTORE_BYTES:
                        raise RestoreUploadError(
                            "that copy is larger than the window "
                            "restores")
                    out.write(tail)
                    break
                keep = len(marker) - 1
                if len(tail) > keep:
                    ready, tail = tail[:-keep], tail[-keep:]
                    written += len(ready)
                    if written > MAX_WINDOW_RESTORE_BYTES:
                        raise RestoreUploadError(
                            "that copy is larger than the window "
                            "restores")
                    out.write(ready)
        if written == 0:
            raise RestoreUploadError("choose the safety copy file first")
    except BaseException:
        try:
            os.unlink(dest)
        except OSError:
            pass
        raise
    return archive_name


def discard_pending(pending: PendingRestore | None) -> None:
    """Remove a previewed staging folder; the shelf is never it."""
    if pending is not None:
        shutil.rmtree(pending.staging, ignore_errors=True)


def prepare_restore(archive: Path, shelf: Path,
                    archive_name: str) -> PendingRestore:
    """Verify and open the copy beside the shelf; apply nothing.

    Every refusal is the restore engine's own (hostile paths, caps,
    unverified state, a cut copy without its catalog) or the staged
    shelf refusing to open, and every refusal removes the staging
    folder and leaves the current shelf exactly as it was.
    """
    staging = shelf.parent / (
        f".{shelf.name}.liv-restore-{secrets.token_hex(6)}")
    try:
        report = restore_backup(archive, staging)
        # Open it here, while refusing is still free: hashes that
        # agree with each other do not prove a shelf can load the
        # state (a hostile or hand-made archive can hash garbage
        # faithfully), and the counts on the preview page must be
        # the opened shelf's, not the archive's say-so.
        from .display import DisplaySettings
        from .drafts import DraftState
        from .identity import load_identity_file
        from .node import Node
        from .reading import ReadingState
        try:
            node = Node("restored", path=staging)
            reading = ReadingState(staging)
            drafts = DraftState(staging)
            DisplaySettings(staging)
            for key in ("curator.key", "node.key"):
                if (staging / key).exists():
                    load_identity_file(staging / key)
        except Exception as error:
            raise BackupError(
                "the copy checks out file by file, but what is "
                f"inside does not open as a shelf ({error}); "
                "nothing was applied") from error
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return PendingRestore(
        name=secrets.token_urlsafe(32), staging=staging,
        archive_name=archive_name, report=report,
        catalog_works=len({record.work_id
                           for record in node.records.values()}),
        collections=len(node.collections),
        drafts=len(drafts.drafts),
        saved_places=len(reading.entries),
        has_curator_key=(staging / "curator.key").exists(),
        has_node_key=(staging / "node.key").exists(),
        created=time.monotonic())


def swap_in_restored(pending: PendingRestore,
                     shelf: Path) -> Path | None:
    """The verified shelf into the shelf's own path, the current
    one kept aside whole. Returns the kept folder, or None when
    there was no folder to keep.

    Renames on one filesystem only -- staging was made beside the
    shelf for exactly this -- so each step is atomic, and a failure
    after the current shelf moved puts it back before reporting.
    Nothing is deleted here, ever.
    """
    aside = None
    if os.path.lexists(shelf):
        stamp = time.strftime("%Y-%m-%d-%H%M%S")
        aside = shelf.parent / (
            f"{shelf.name}-antes-da-restauracao-{stamp}-"
            f"{secrets.token_hex(3)}")
        os.rename(shelf, aside)
    try:
        os.rename(pending.staging, shelf)
    except OSError:
        if aside is not None:
            os.rename(aside, shelf)
        raise
    return aside


def swap_back(pending: PendingRestore, shelf: Path,
              aside: Path | None) -> None:
    """Undo :func:`swap_in_restored` when the restored shelf will
    not open in place after all: it returns to its staging name
    and the kept shelf returns to its own path."""
    os.rename(shelf, pending.staging)
    if aside is not None:
        os.rename(aside, shelf)


class ShelfGate:
    """Ordinary requests together; the folder swap alone.

    The reader is threaded, so a page rendering the old node while
    its folder is renamed under it could save old state into the
    restored shelf. Every request therefore passes this gate
    shared -- pages never wait for each other -- and the one
    confirmation that swaps folders passes it exclusively, waiting
    for the requests already inside and holding new ones at the
    door for the length of two renames and one shelf load. Writers
    go first once waiting, so a busy window cannot postpone the
    swap forever.
    """

    def __init__(self) -> None:
        import threading
        self._condition = threading.Condition()
        self._readers = 0
        self._writer = False
        self._writers_waiting = 0

    def shared(self):
        gate = self

        class _Shared:
            def __enter__(self):
                with gate._condition:
                    while gate._writer or gate._writers_waiting:
                        gate._condition.wait()
                    gate._readers += 1

            def __exit__(self, *exc):
                with gate._condition:
                    gate._readers -= 1
                    gate._condition.notify_all()

        return _Shared()

    def exclusive(self):
        gate = self

        class _Exclusive:
            def __enter__(self):
                with gate._condition:
                    gate._writers_waiting += 1
                    try:
                        while gate._writer or gate._readers:
                            gate._condition.wait()
                    finally:
                        gate._writers_waiting -= 1
                    gate._writer = True

            def __exit__(self, *exc):
                with gate._condition:
                    gate._writer = False
                    gate._condition.notify_all()

        return _Exclusive()
