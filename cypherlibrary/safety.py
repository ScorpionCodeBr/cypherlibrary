"""Local anti-spam and content-safety controls for LIV (CypherLibrary).

This module provides two local, operator-controlled layers that sit
beside ``trust.py`` (curator blocklist) and ``policy.py`` (pinning
policy) without introducing any central server or global takedown:

1. **Anti-spam admission ledger** (:class:`AdmissionPolicy`,
   :class:`AdmissionLedger`):
   - Per-curator sliding window (hourly and daily caps on newly synced
     catalog records, keyed strictly on node-observed receipt time,
     never curator-asserted ``created_at``).
   - Daily new-curator Sybil budget bounding how many previously unseen
     curator keys may start introducing records per day.
   - Operator-exempt curators (e.g. this shelf's own key or explicitly
     followed curators) are never throttled.
   - Persisted atomically to ``admission.json`` when the node has a
     data directory (corrupt state resets the window cleanly instead
     of bricking the shelf).

2. **Unwanted & illegal content defense** (:class:`ContentDenylist`,
   :class:`ContentFilter`):
   - Persistent content-hash denylist (``content_denylist.json``) keyed
     by verified ``work_id`` (SHA-256) with reason categories
     (``illegal``, ``csam``, ``malware``, ``spam``, ``unwanted``,
     ``custom``). **Fails closed**: a corrupt denylist file raises
     :class:`SafetyError` rather than silently forgetting banned hashes.
   - Canonical JSON export/import (:meth:`ContentDenylist.export_bundle`,
     :meth:`ContentDenylist.import_bundle`) so volunteer operators can
     locally subscribe to trusted community or legal hash blocklists
     without any central takedown authority.
   - Local metadata filter (:class:`ContentFilter`, persisted fail-closed
     to ``content_filter.json``) blocking unwanted tags or accent-folded
     terms in titles, authors, tags, or descriptions during sync.
"""

from __future__ import annotations

import collections
import json
import os
import tempfile
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from .work import is_valid_work_id

HOUR_SECONDS = 3600.0
DAY_SECONDS = 86400.0

ADMISSION_FILE = "admission.json"
ADMISSION_FORMAT = "cypherlibrary-admission/1"
CONTENT_DENYLIST_FILE = "content_denylist.json"
CONTENT_DENYLIST_FORMAT = "cypherlibrary-content-denylist/1"
CONTENT_FILTER_FILE = "content_filter.json"
CONTENT_FILTER_FORMAT = "cypherlibrary-content-filter/1"

MAX_TRACKED_CURATORS = 10_000
MAX_DENYLIST_ENTRIES = 100_000
MAX_FILTER_ENTRIES = 512
MAX_FILTER_TERM_LENGTH = 120
MAX_REASON_NOTE_LENGTH = 240
MAX_STATE_BYTES = 16 * 1024 * 1024

VALID_DENY_REASONS = frozenset({
    "illegal", "csam", "malware", "spam", "unwanted", "custom",
})


class SafetyError(ValueError):
    """Raised when a fail-closed safety state file or bundle is invalid."""


def _fold_text(text: str) -> str:
    """Case- and accent-folded text for reliable local matching."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(stripped.lower().split())


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False).encode("utf-8")
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        try:
            os.write(fd, raw)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _read_bounded_json(path: Path, label: str) -> dict:
    try:
        if path.is_symlink():
            raise SafetyError(f"{label} must not be a symlink: {path}")
        size = path.stat().st_size
        if size > MAX_STATE_BYTES:
            raise SafetyError(f"{label} exceeds size cap ({size} bytes)")
        data = json.loads(path.read_text(encoding="utf-8"))
    except SafetyError:
        raise
    except (OSError, ValueError, UnicodeDecodeError) as error:
        raise SafetyError(f"unreadable {label} in {path}: {error}") from error
    if not isinstance(data, dict):
        raise SafetyError(f"{label} in {path} must be a JSON object")
    return data


# -- Anti-spam admission policy & ledger ----------------------------------

@dataclass(frozen=True)
class AdmissionPolicy:
    """Sliding-window anti-spam quotas for synced catalog records."""

    max_records_per_curator_per_hour: int = 200
    max_records_per_curator_per_day: int = 1000
    max_new_curators_per_day: int = 100
    exempt_curators: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        for attr in ("max_records_per_curator_per_hour",
                     "max_records_per_curator_per_day",
                     "max_new_curators_per_day"):
            val = getattr(self, attr)
            if isinstance(val, bool) or not isinstance(val, int) or val < 0:
                raise ValueError(f"{attr} must be a non-negative integer")
        cleaned = frozenset(
            str(k).strip().lower() for k in (self.exempt_curators or ())
            if str(k).strip())
        object.__setattr__(self, "exempt_curators", cleaned)


class AdmissionLedger:
    """Per-curator sliding-window rate limiter + new-curator Sybil budget."""

    def __init__(self, policy: AdmissionPolicy | None = None,
                 path: Path | None = None,
                 clock=time.time) -> None:
        self.policy = policy or AdmissionPolicy()
        self.path = (Path(path) / ADMISSION_FILE) if path is not None else None
        self._clock = clock
        self._lock = threading.Lock()
        self._events: dict[str, collections.deque[float]] = {}
        self._new_curators: collections.deque[float] = collections.deque()
        self.refused_total: int = 0
        self.refused_quota: int = 0
        self.refused_new_curator: int = 0
        if self.path is not None and os.path.lexists(self.path):
            self._load()

    def _prune_locked(self, now: float) -> None:
        cutoff = now - DAY_SECONDS
        while self._new_curators and self._new_curators[0] <= cutoff:
            self._new_curators.popleft()
        empty = []
        for curator, dq in self._events.items():
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if not dq:
                empty.append(curator)
        for curator in empty:
            del self._events[curator]

    def _load(self) -> None:
        try:
            data = _read_bounded_json(self.path, "admission ledger")
            if data.get("format") != ADMISSION_FORMAT:
                return
            now = float(self._clock())
            cutoff = now - DAY_SECONDS
            raw_new = data.get("new_curators", [])
            if isinstance(raw_new, list):
                for ts in raw_new[-MAX_TRACKED_CURATORS:]:
                    if isinstance(ts, (int, float)) and ts > cutoff:
                        self._new_curators.append(float(ts))
            raw_events = data.get("events", {})
            if isinstance(raw_events, dict):
                for curator, times in list(raw_events.items())[:MAX_TRACKED_CURATORS]:
                    if not isinstance(curator, str) or not isinstance(times, list):
                        continue
                    kept = [float(t) for t in times[-10_000:]
                            if isinstance(t, (int, float)) and t > cutoff]
                    if kept:
                        self._events[curator.strip().lower()] = collections.deque(kept)
        except SafetyError:
            # Forgetting anti-spam quota on corruption is safe (unlike
            # forgetting a content ban), so reset cleanly.
            self._events.clear()
            self._new_curators.clear()

    def _save_locked(self) -> None:
        if self.path is None:
            return
        payload = {
            "format": ADMISSION_FORMAT,
            "new_curators": list(self._new_curators),
            "events": {k: list(dq) for k, dq in self._events.items()},
        }
        try:
            _atomic_write_json(self.path, payload)
        except OSError:
            pass

    def admit(self, curator_key: str, *,
              extra_exempt: frozenset[str] = frozenset()) -> tuple[bool, str]:
        """Check and record one new catalog record from ``curator_key``.

        Returns ``(True, "ok")`` if admitted, or ``(False, reason)`` if
        refused by hourly quota, daily quota, or new-curator Sybil budget.
        """
        key = (curator_key or "").strip().lower()
        if not key:
            return False, "invalid_curator"
        if key in self.policy.exempt_curators or key in extra_exempt:
            return True, "exempt"
        now = float(self._clock())
        with self._lock:
            self._prune_locked(now)
            dq = self._events.get(key)
            is_new = dq is None
            if is_new:
                if len(self._events) >= MAX_TRACKED_CURATORS:
                    self.refused_total += 1
                    self.refused_new_curator += 1
                    return False, "tracked_cap"
                if (self.policy.max_new_curators_per_day > 0
                        and len(self._new_curators)
                        >= self.policy.max_new_curators_per_day):
                    self.refused_total += 1
                    self.refused_new_curator += 1
                    return False, "new_curator_budget"
            else:
                if (self.policy.max_records_per_curator_per_day > 0
                        and len(dq)
                        >= self.policy.max_records_per_curator_per_day):
                    self.refused_total += 1
                    self.refused_quota += 1
                    return False, "daily_quota"
                if self.policy.max_records_per_curator_per_hour > 0:
                    hour_cutoff = now - HOUR_SECONDS
                    in_hour = sum(1 for ts in dq if ts > hour_cutoff)
                    if in_hour >= self.policy.max_records_per_curator_per_hour:
                        self.refused_total += 1
                        self.refused_quota += 1
                        return False, "hourly_quota"
            if is_new:
                dq = collections.deque()
                self._events[key] = dq
                self._new_curators.append(now)
            dq.append(now)
            self._save_locked()
            return True, "ok"

    def stats(self) -> dict:
        with self._lock:
            return {
                "tracked_curators": len(self._events),
                "new_curators_24h": len(self._new_curators),
                "refused_total": self.refused_total,
                "refused_quota": self.refused_quota,
                "refused_new_curator": self.refused_new_curator,
            }


# -- Content-hash denylist (illegal / unwanted content) -------------------

class ContentDenylist:
    """Fail-closed local denylist of banned content hashes (``work_id``)."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = (Path(path) / CONTENT_DENYLIST_FILE) if path is not None else None
        self._lock = threading.Lock()
        # work_id -> {"reason": str, "note": str, "added_at": int}
        self._entries: dict[str, dict] = {}
        if self.path is not None and os.path.lexists(self.path):
            self._load()

    def _load(self) -> None:
        data = _read_bounded_json(self.path, "content denylist")
        if data.get("format") != CONTENT_DENYLIST_FORMAT:
            raise SafetyError(
                f"unsupported content denylist format in {self.path}")
        entries = data.get("entries")
        if not isinstance(entries, dict):
            raise SafetyError(
                f"content denylist entries in {self.path} must be an object")
        if len(entries) > MAX_DENYLIST_ENTRIES:
            raise SafetyError("content denylist exceeds maximum entries")
        loaded: dict[str, dict] = {}
        for work_id, meta in entries.items():
            if not is_valid_work_id(work_id) or not isinstance(meta, dict):
                raise SafetyError(
                    f"invalid denylist entry {work_id!r} in {self.path}")
            reason = str(meta.get("reason", "illegal")).strip().lower()
            if reason not in VALID_DENY_REASONS:
                raise SafetyError(
                    f"invalid denylist reason {reason!r} in {self.path}")
            note = str(meta.get("note", ""))[:MAX_REASON_NOTE_LENGTH]
            added_at = int(meta.get("added_at", 0))
            loaded[work_id] = {
                "reason": reason, "note": note, "added_at": added_at,
            }
        self._entries = loaded

    def _save_locked(self) -> None:
        if self.path is None:
            return
        _atomic_write_json(self.path, {
            "format": CONTENT_DENYLIST_FORMAT,
            "entries": self._entries,
        })

    def is_denied(self, work_id: str) -> bool:
        with self._lock:
            return work_id in self._entries

    def reason_for(self, work_id: str) -> str | None:
        with self._lock:
            entry = self._entries.get(work_id)
            return entry["reason"] if entry else None

    def deny(self, work_id: str, reason: str = "illegal",
             note: str = "") -> bool:
        """Ban ``work_id`` locally and persist fail-closed."""
        if not is_valid_work_id(work_id):
            raise SafetyError(f"invalid work_id: {work_id!r}")
        clean_reason = (reason or "illegal").strip().lower()
        if clean_reason not in VALID_DENY_REASONS:
            raise SafetyError(f"invalid reason: {reason!r}")
        clean_note = (note or "").strip()[:MAX_REASON_NOTE_LENGTH]
        with self._lock:
            if (work_id not in self._entries
                    and len(self._entries) >= MAX_DENYLIST_ENTRIES):
                raise SafetyError("content denylist is full")
            already = work_id in self._entries
            self._entries[work_id] = {
                "reason": clean_reason,
                "note": clean_note,
                "added_at": int(time.time()),
            }
            self._save_locked()
            return not already

    def allow(self, work_id: str) -> bool:
        with self._lock:
            removed = self._entries.pop(work_id, None) is not None
            if removed:
                self._save_locked()
            return removed

    def all_ids(self) -> frozenset[str]:
        with self._lock:
            return frozenset(self._entries.keys())

    def export_bundle(self) -> dict:
        """Export a portable canonical JSON blocklist bundle."""
        with self._lock:
            return {
                "format": CONTENT_DENYLIST_FORMAT,
                "entries": {
                    wid: dict(meta)
                    for wid, meta in sorted(self._entries.items())
                },
            }

    def import_bundle(self, bundle: dict) -> int:
        """Merge a validated blocklist bundle into this local denylist."""
        if not isinstance(bundle, dict) or \
                bundle.get("format") != CONTENT_DENYLIST_FORMAT:
            raise SafetyError("invalid content denylist bundle format")
        entries = bundle.get("entries")
        if not isinstance(entries, dict):
            raise SafetyError("bundle entries must be a JSON object")
        if len(entries) > MAX_DENYLIST_ENTRIES:
            raise SafetyError("bundle exceeds maximum entries")
        added = 0
        with self._lock:
            for work_id, meta in entries.items():
                if not is_valid_work_id(work_id) or not isinstance(meta, dict):
                    raise SafetyError(f"invalid work_id in bundle: {work_id!r}")
                reason = str(meta.get("reason", "illegal")).strip().lower()
                if reason not in VALID_DENY_REASONS:
                    raise SafetyError(f"invalid reason in bundle: {reason!r}")
                if work_id in self._entries:
                    continue
                if len(self._entries) >= MAX_DENYLIST_ENTRIES:
                    raise SafetyError("content denylist is full")
                self._entries[work_id] = {
                    "reason": reason,
                    "note": str(meta.get("note", ""))[:MAX_REASON_NOTE_LENGTH],
                    "added_at": int(meta.get("added_at", int(time.time()))),
                }
                added += 1
            if added:
                self._save_locked()
        return added


# -- Local unwanted-content metadata filter (tags & terms) ----------------

@dataclass(frozen=True)
class ContentFilter:
    """Operator-configured local filter refusing unwanted tags or terms."""

    blocked_tags: frozenset[str] = field(default_factory=frozenset)
    blocked_terms: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        for attr in ("blocked_tags", "blocked_terms"):
            raw = getattr(self, attr) or ()
            if len(raw) > MAX_FILTER_ENTRIES:
                raise SafetyError(f"{attr} exceeds {MAX_FILTER_ENTRIES} entries")
            cleaned = set()
            for item in raw:
                if not isinstance(item, str):
                    raise SafetyError(f"{attr} entries must be strings")
                folded = _fold_text(item)
                if not folded:
                    continue
                if len(folded) > MAX_FILTER_TERM_LENGTH:
                    raise SafetyError(f"{attr} entry too long")
                cleaned.add(folded)
            object.__setattr__(self, attr, frozenset(cleaned))

    @property
    def is_empty(self) -> bool:
        return not self.blocked_tags and not self.blocked_terms

    def match_reason(self, *, title: str = "", author: str = "",
                     tags: tuple[str, ...] | list[str] = (),
                     description: str = "") -> str | None:
        """Return the matched rule label if blocked, or None if allowed."""
        if self.is_empty:
            return None
        if self.blocked_tags and tags:
            for tag in tags:
                folded = _fold_text(str(tag))
                if folded in self.blocked_tags:
                    return f"tag:{folded}"
        if self.blocked_terms:
            haystack = " ".join(
                _fold_text(part)
                for part in (title, author, description,
                             " ".join(str(t) for t in (tags or ())))
                if part)
            for term in sorted(self.blocked_terms):
                if term in haystack:
                    return f"term:{term}"
        return None

    def to_dict(self) -> dict:
        return {
            "format": CONTENT_FILTER_FORMAT,
            "blocked_tags": sorted(self.blocked_tags),
            "blocked_terms": sorted(self.blocked_terms),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ContentFilter":
        if not isinstance(data, dict) or \
                data.get("format") != CONTENT_FILTER_FORMAT:
            raise SafetyError("invalid content filter format")
        return cls(
            blocked_tags=frozenset(data.get("blocked_tags") or ()),
            blocked_terms=frozenset(data.get("blocked_terms") or ()),
        )

    def save(self, directory: Path) -> None:
        _atomic_write_json(Path(directory) / CONTENT_FILTER_FILE,
                           self.to_dict())

    @classmethod
    def load(cls, directory: Path) -> "ContentFilter":
        path = Path(directory) / CONTENT_FILTER_FILE
        if not os.path.lexists(path):
            return cls()
        return cls.from_dict(_read_bounded_json(path, "content filter"))
