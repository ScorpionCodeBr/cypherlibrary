"""Writing drafts: unpublished words, kept only on this machine.

The Write page used to have exactly one exit -- publish -- so
closing the window, clicking away, or losing power destroyed up
to a million characters of unpublished work. A draft is the
explicit second exit: the writer asks, the form's fields land in
``drafts.json`` beside the shelf's other state, and reopening
Write brings them back.

A draft is *personal and local only*, exactly like reading
progress: never signed, never catalogued, never synced, bundled,
gossiped, or searched. Nothing about it is a record -- it has no
work ID, no key, and no claim -- until the writer publishes, at
which point the ordinary ``add_work`` path makes a real work and
the draft it came from is cleared. The one place it does travel
is the owner's own local backup, owner-only like reading progress:
losing the draft in a restore would be the original failure
again.

Many named drafts, each with its own identity: two texts in
progress coexist, keeping the draft that is open updates that
draft only, keeping as a new draft is an explicit other choice,
and publishing clears the draft that was published -- never a
different text that happened to share its context. A draft file
from before identities existed loads whole, each entry minted an
identity on the way in. There is no autosave here on purpose: the
reader's pages run
no script at all (the CSP forbids it), so saving is a button the
writer presses; an autosave slice would have to pay for a script
nonce on the Write page alone, and is named as such rather than
smuggled in.

The file can arrive from elsewhere -- a restored backup, a copied
shelf -- so loading treats it as hostile input: bounded read,
symlinks refused unfollowed, contexts that are not the new work
or a valid work ID skipped, only the form's own fields kept, every
field capped as the form caps it. A damaged file opens Write
empty with a warning, never an error page, and the next save
replaces it. Saving writes through an exclusively created
temporary file (mode 0600 -- unpublished words are private) and
renames it over ``drafts.json``; if saving fails, memory rolls
back to what is still on disk.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from .catalog import WORK_KINDS
from .statefile import read_state_json
from .work import is_valid_work_id

FILENAME = "drafts.json"
# The Write form's own caps (reader.MAX_WRITE_TEXT_CHARS, and the
# short fields' maxlength); a test holds the text caps equal, so a
# draft can always hold everything the form can publish, whole.
MAX_DRAFT_TEXT_CHARS = 1_000_000
MAX_DRAFT_FIELD_CHARS = 500
# Fifty simultaneous texts in progress is generous; the cap only
# bounds what a planted file or a runaway client can pin.
MAX_DRAFTS = 50
# Fifty drafts at the text cap in the widest UTF-8, with room for
# JSON escaping; anything larger was not written by this module.
MAX_FILE_BYTES = 256 * 1024 * 1024
MAX_SCANNED_ENTRIES = 10_000
MAX_FUTURE_SKEW_SECONDS = 24 * 60 * 60
# Exactly the Write form's fields. A token, a key, or anything
# else a form or a planted file carries is never kept.
_DRAFT_ID = re.compile(r"[0-9a-f]{32}")


def is_valid_draft_id(value: object) -> bool:
    return isinstance(value, str) and bool(_DRAFT_ID.fullmatch(value))


DRAFT_FIELDS = ("title", "kind", "author", "language",
                "license_choice", "license_custom", "tags",
                "edition_of", "text")


class DraftConflict(ValueError):
    """The draft changed after the form was opened.

    Carries the version actually kept, so the page can name it and
    offer it one click away; nothing was overwritten.
    """

    def __init__(self, message: str, draft: "Draft") -> None:
        super().__init__(message)
        self.draft = draft


class DraftUnknown(ValueError):
    """An identity this machine does not keep: discarded,
    published, or never here.  Said plainly, never silently
    turned into a new draft or a blank form with no word."""


def _whole(values: dict) -> dict:
    """Every draft field, blank where absent, so two spellings of
    the same form compare as the same words."""
    return {name: values.get(name, "") for name in DRAFT_FIELDS}


def draft_stamp(context: str, values: dict) -> str:
    """The version a form was opened from, over the kept fields.

    Content, not a clock: two saves in one second still differ,
    a draft changed back to exactly what a tab saw is that tab's
    version again, and files written before stamps existed need
    no migration.  It rides only in this machine's own form,
    beside the very words it stamps.
    """
    return hashlib.sha256(json.dumps(
        [context, _whole(values)], ensure_ascii=False,
        sort_keys=True).encode("utf-8")).hexdigest()


def _context_of(values: dict) -> str:
    edition = str(values.get("edition_of", "")).strip()
    if edition and not is_valid_work_id(edition):
        raise ValueError(
            "that edition link is not a work ID; clear it, or paste "
            "the work ID from the earlier edition's page, and keep "
            "the draft again")
    return edition


def _clean(values: object) -> dict | None:
    """The form's fields, capped, or None if not sane.

    Unknown keys are dropped rather than refused (a form carries
    its token; a planted file may carry anything), but a known
    field of the wrong type or past its cap refuses the whole
    entry: silently cutting someone's words is the failure this
    module exists to end.
    """
    if not isinstance(values, dict):
        return None
    clean = {}
    for name in DRAFT_FIELDS:
        value = values.get(name)
        if value is None:
            continue
        if not isinstance(value, str):
            return None
        cap = (MAX_DRAFT_TEXT_CHARS if name == "text"
               else MAX_DRAFT_FIELD_CHARS)
        if len(value) > cap:
            return None
        clean[name] = value
    if clean.get("kind", "") not in WORK_KINDS:
        return None
    edition = clean.get("edition_of", "").strip()
    if edition and not is_valid_work_id(edition):
        return None
    return clean


@dataclass
class Draft:
    context: str  # "" for the new work, else the edition's work ID
    values: dict = field(default_factory=dict)
    saved_at: int = 0
    draft_id: str = ""

    @property
    def stamp(self) -> str:
        return draft_stamp(self.context, self.values)

    def to_dict(self) -> dict:
        return {"context": self.context, "values": self.values,
                "saved_at": self.saved_at, "draft_id": self.draft_id}

    @classmethod
    def from_dict(cls, data: object) -> "Draft | None":
        if not isinstance(data, dict):
            return None
        context = data.get("context")
        saved_at = data.get("saved_at")
        if not isinstance(context, str) or (
                context and not is_valid_work_id(context)):
            return None
        if not isinstance(saved_at, int) \
                or isinstance(saved_at, bool) or saved_at < 0 \
                or saved_at > time.time() + MAX_FUTURE_SKEW_SECONDS:
            return None
        values = _clean(data.get("values"))
        if values is None:
            return None
        # The context and the form must agree, or reopening one
        # draft would quietly publish into another.
        if values.get("edition_of", "").strip() != context:
            return None
        draft_id = data.get("draft_id")
        if draft_id is None:
            # A file from before drafts had identities: the words
            # are real, so they load, minted an identity here.
            draft_id = secrets.token_hex(16)
        elif not is_valid_draft_id(draft_id):
            return None
        return cls(context, values, saved_at, draft_id)


class DraftState:
    """The drafts of one shelf, persisted when it has a home."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else None
        self.drafts: dict[str, Draft] = {}
        # True when a file was there and could not be read, so the
        # Write page can say so instead of pretending no draft
        # ever existed.
        self.load_error = False
        # One lock around memory and disk together: two windows
        # keeping drafts at once leave one whole file, never a
        # blend, and a reader never sees a half-saved state.
        self._lock = threading.Lock()
        if self.path:
            self._load()

    def _file(self) -> Path:
        assert self.path is not None
        return self.path / FILENAME

    def _load(self) -> None:
        try:
            data = read_state_json(self._file(), MAX_FILE_BYTES)
        except FileNotFoundError:
            return
        except (OSError, ValueError):
            self.load_error = True
            return
        if not isinstance(data, list):
            self.load_error = True
            return
        for item in data[:MAX_SCANNED_ENTRIES]:
            draft = Draft.from_dict(item)
            if draft is None:
                continue
            # One identity is one draft: a repeated id in a
            # planted file never becomes two, and the first
            # entry stands.
            if draft.draft_id not in self.drafts \
                    and len(self.drafts) < MAX_DRAFTS:
                self.drafts[draft.draft_id] = draft

    def _save_file(self) -> None:
        if not self.path:
            return
        self.path.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            [d.to_dict() for d in self.drafts.values()],
            ensure_ascii=False, indent=1)
        handle, tmp = tempfile.mkstemp(
            dir=self.path, prefix=".drafts-", suffix=".tmp")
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
        self.load_error = False

    def all(self) -> list[Draft]:
        """Every kept draft, most recently kept first."""
        with self._lock:
            ordered = sorted(
                enumerate(self.drafts.values()),
                key=lambda pair: (pair[1].saved_at, pair[0]))
            return [draft for _, draft in reversed(ordered)]

    def by_id(self, draft_id: str) -> Draft | None:
        if not is_valid_draft_id(draft_id):
            return None
        with self._lock:
            return self.drafts.get(draft_id)

    def get(self, context: str) -> Draft | None:
        """The most recently kept draft of one context, if any."""
        return next((d for d in self.all() if d.context == context),
                    None)

    def check_open(self, draft_id: str, expected_stamp: str = "",
                   values: dict | None = None) -> Draft | None:
        """The draft a form names, if it may still act on it.

        Blank names no draft.  An identity not kept here raises
        :class:`DraftUnknown`; a version that is no longer the
        kept one raises :class:`DraftConflict` -- unless the
        submitted fields are exactly what is kept, which is a
        refresh of work already safe, not a rival version.  A
        missing stamp is no free pass: a form that cannot name
        the version it saw does not overwrite one.
        """
        if not draft_id:
            return None
        draft = self.by_id(draft_id)
        if draft is None:
            raise DraftUnknown("draft not on this machine")
        if expected_stamp == draft.stamp:
            return draft
        if values is not None:
            clean = _clean(values)
            if clean is not None \
                    and clean.get("edition_of", "").strip() \
                    == draft.context \
                    and _whole(clean) == _whole(draft.values):
                return draft
        raise DraftConflict("draft changed since it was opened", draft)

    def save(self, values: dict, draft_id: str = "",
             expected_stamp: str = "") -> Draft:
        """Keep one draft. Raises ValueError, keeping nothing, on
        anything past the form's caps -- never a silent cut.

        A ``draft_id`` this machine really keeps updates that
        draft, and only it, and only from the version the form
        was opened from: a stale tab raises
        :class:`DraftConflict` with the newer draft untouched,
        and an unknown identity raises :class:`DraftUnknown`
        instead of quietly becoming a new draft.  Blank is a new
        draft, except that re-sending exactly a kept draft -- the
        whole form, words and fields alike -- is that draft again,
        never a twin.  That holds for the explicit "keep as a new
        draft" too, which arrives here with no identity: it is the
        rescue button, pressed exactly under stress, so a double
        click or four clicks at once must land one draft, under
        the lock, and come back to it.  A different text, or the
        same words under different fields, is a different form
        and still creates the new draft that was asked for.
        """
        context = _context_of(values)
        text = values.get("text", "")
        if isinstance(text, str) and len(text) > MAX_DRAFT_TEXT_CHARS:
            raise ValueError("draft text over the cap")
        clean = _clean(values)
        if clean is None:
            raise ValueError("draft fields over the cap")
        clean["edition_of"] = context
        with self._lock:
            previous = (self.drafts.get(draft_id)
                        if is_valid_draft_id(draft_id) else None)
            if draft_id and previous is None:
                raise DraftUnknown("draft not on this machine")
            if previous is not None:
                if _whole(clean) == _whole(previous.values) \
                        and context == previous.context:
                    return previous  # a refresh; already safe
                if expected_stamp != previous.stamp:
                    raise DraftConflict(
                        "draft changed since it was opened", previous)
            else:
                same = next(
                    (d for d in self.drafts.values()
                     if d.context == context
                     and _whole(d.values) == _whole(clean)), None)
                if same is not None:
                    return same
            if previous is None and len(self.drafts) >= MAX_DRAFTS:
                raise ValueError("too many drafts")
            draft = Draft(context, clean, int(time.time()),
                          previous.draft_id if previous
                          else secrets.token_hex(16))
            # Reinserted, so among drafts kept in the same second
            # the one kept last still reads as the latest.
            self.drafts.pop(draft.draft_id, None)
            self.drafts[draft.draft_id] = draft
            try:
                self._save_file()
            except BaseException:
                if previous is None:
                    del self.drafts[draft.draft_id]
                else:
                    self.drafts[draft.draft_id] = previous
                raise
        return draft

    def discard_id(self, draft_id: str,
                   expected_stamp: str | None = None) -> bool:
        """Forget exactly one draft. True if there was one.

        With a stamp, only the version that was shown goes: a
        draft changed after its discard confirmation raises
        :class:`DraftConflict` and stays, so confirming an old
        page never erases newer words unseen.
        """
        if not is_valid_draft_id(draft_id):
            return False
        with self._lock:
            kept = self.drafts.get(draft_id)
            if kept is not None and expected_stamp is not None \
                    and expected_stamp != kept.stamp:
                raise DraftConflict(
                    "draft changed since it was opened", kept)
            previous = self.drafts.pop(draft_id, None)
            if previous is None:
                return False
            try:
                self._save_file()
            except BaseException:
                self.drafts[draft_id] = previous
                raise
            return True

    def discard(self, context: str) -> bool:
        """Forget the latest draft of a context (older callers)."""
        if context and not is_valid_work_id(context):
            return False
        draft = self.get(context)
        return self.discard_id(draft.draft_id) if draft else False

    def discard_published(self, context: str, text: str,
                          draft_id: str = "",
                          expected_stamp: str = "") -> bool:
        """Clear the draft that was published, and no other.

        The open draft names itself and the version it was opened
        from; a draft changed since (even during the publication
        itself) is newer work and stays, unless it holds exactly
        the published words.  Without a name (a form from before
        identities, a direct call), only a draft of the same
        context holding exactly the published words goes --
        publishing one text never erases a different one.
        """
        kept = self.by_id(draft_id)
        if kept is not None:
            if expected_stamp and expected_stamp != kept.stamp \
                    and kept.values.get("text", "") != text:
                return False
            return self.discard_id(draft_id)
        match = next(
            (d for d in self.all() if d.context == context
             and d.values.get("text", "") == text), None)
        return self.discard_id(match.draft_id) if match else False
