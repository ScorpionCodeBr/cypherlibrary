"""Containers shared between the network threads and the reader.

A shelf with the network switched on is genuinely multi-threaded:
background sync ingests records, manifests, and chunks while the
reader renders the home page and the peer server answers
``/catalog``, each on its own thread, all over the same dicts. A
plain dict punishes exactly that shape -- an insertion landing
mid-iteration raises ``RuntimeError: dictionary changed size
during iteration`` in the *reading* thread, which used to cut the
catalog or home-page connection with no answer at all (reproduced
by inserting records from one thread while another listed the
catalog).

:class:`LockedDict` and :class:`LockedSet` close that at the
container, the one place every route passes through -- sync ingest,
bundle import writing ``node.records`` directly, the reader adding
a book, the CLI, saves -- instead of asking hundreds of call sites
to remember a lock and hoping none was missed:

- every mutation and every single-item read runs under a reentrant
  lock, so a reader never sees a half-indexed record (the indexed
  subclasses in node.py hold the same lock across the dict write
  and the index update);
- every iteration -- ``iter()``, ``keys()``, ``values()``,
  ``items()``, ``copy()``, set algebra -- answers from a snapshot
  taken under the lock, so a listing is one coherent moment and
  the lock is already released while the caller renders, sorts,
  validates, or serializes it.

The lock is therefore only ever held for in-memory container work:
never across network or disk I/O, never across rendering, and never
across a callback into caller code (keys are strings, values are
plain records). A node hands *one* lock to all of its containers,
so code that needs several of them at the same moment -- the
``/catalog`` snapshot, the nested holdings dicts -- can hold that
lock across the snapshots and still release it before doing any
real work with them. Reentrancy is what makes that safe: the
containers re-acquire the lock their caller already holds.

Honest limits. This makes each container operation and each
listing safe; it does not make multi-step *logical* operations
atomic. A work unpinned between a page listing it and the click
that opens it is still simply gone by the click (the pages already
answered that with "not found" or an integrity error), and two
writers racing the same key still end with whoever wrote last --
sync rounds are serialized by the network service, and the reader
is one person, so the remaining races are the benign kind. A
snapshot also costs a shallow copy per listing; every listing was
already linear in the container, so the shape of the cost does not
change. Bypassing the class -- ``dict.__setitem__(node.records,
...)``, or swapping a plain dict in wholesale -- bypasses the lock
too, exactly as it already bypassed the indexes; nothing in the
codebase does either.
"""

from __future__ import annotations

import functools
import threading


def locked(method):
    """Run one container method under the container's lock.

    For the indexed subclasses in node.py, whose mutations touch
    the dict and its indexes together: the whole method is the
    critical section, and reentrancy lets it call the locked base
    methods (``super().__setitem__``, ``self.get``, ``del self[k]``)
    without deadlocking on itself.
    """
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapper


class LockedDict(dict):
    """A dict whose iterations are snapshots (see module docstring).

    ``lock`` lets several containers share one reentrant lock (a
    node's whole state); without it the dict carries its own.
    Views returned by ``keys()``/``values()``/``items()`` are real
    dict views -- of the snapshot -- so view algebra
    (``chunks.keys() == on_disk.keys()``) keeps working, against
    one coherent moment instead of a moving target.
    """

    def __init__(self, *args, lock=None, **kwargs):
        self._lock = lock if lock is not None else threading.RLock()
        super().__init__()
        if args or kwargs:
            self.update(*args, **kwargs)

    def snapshot(self) -> dict:
        """A plain dict holding this dict's contents right now."""
        with self._lock:
            # Not dict.copy(self): on a subclass that routes back
            # through keys(), which is the snapshot being taken.
            # The base-class items view walks the live storage,
            # which the lock is holding still.
            return dict(dict.items(self))

    # -- iteration: always the snapshot, never the live dict ------
    def __iter__(self):
        return iter(self.snapshot())

    def __reversed__(self):
        return reversed(list(self.snapshot()))

    def keys(self):
        return self.snapshot().keys()

    def values(self):
        return self.snapshot().values()

    def items(self):
        return self.snapshot().items()

    def copy(self):
        return self.snapshot()

    def __repr__(self):
        return repr(self.snapshot())

    def __or__(self, other):
        return self.snapshot() | other

    def __ror__(self, other):
        return other | self.snapshot()

    def __eq__(self, other):
        if isinstance(other, LockedDict):
            other = other.snapshot()
        return self.snapshot() == other

    # ``__hash__`` stays dict's (None): defining __eq__ would
    # otherwise be the only change, and unhashable is correct.
    __hash__ = None  # type: ignore[assignment]

    # -- single-item reads: never a half-indexed moment -----------
    @locked
    def __getitem__(self, key):
        return super().__getitem__(key)

    @locked
    def __contains__(self, key):
        return super().__contains__(key)

    @locked
    def __len__(self):
        return super().__len__()

    @locked
    def get(self, key, default=None):
        return super().get(key, default)

    # -- mutations --------------------------------------------------
    @locked
    def __setitem__(self, key, value):
        super().__setitem__(key, value)

    @locked
    def __delitem__(self, key):
        super().__delitem__(key)

    @locked
    def pop(self, key, *default):
        return super().pop(key, *default)

    @locked
    def popitem(self):
        return super().popitem()

    @locked
    def clear(self):
        super().clear()

    @locked
    def setdefault(self, key, default=None):
        return super().setdefault(key, default)

    def update(self, *args, **kwargs):
        # A LockedDict argument is snapshotted first, before our
        # own lock is taken: dict.update would otherwise walk its
        # live storage in C without its lock, and taking two nodes'
        # locks in opposite orders is how deadlocks are born.
        args = tuple(
            arg.snapshot() if isinstance(arg, LockedDict) else arg
            for arg in args)
        with self._lock:
            super().update(*args, **kwargs)

    def __ior__(self, other):
        self.update(other)
        return self


class LockedSet(set):
    """A set whose iterations are snapshots (see module docstring).

    Set algebra answers plain sets built from the snapshot, so
    ``pinned - set(manifests)`` judges one moment. In-place
    operators mutate under the lock.
    """

    def __init__(self, *args, lock=None):
        self._lock = lock if lock is not None else threading.RLock()
        super().__init__()
        if args:
            self.update(*args)

    def snapshot(self) -> set:
        """A plain set holding this set's contents right now."""
        with self._lock:
            return set.copy(self)

    # -- iteration and algebra: the snapshot -----------------------
    def __iter__(self):
        return iter(self.snapshot())

    def copy(self):
        return self.snapshot()

    def __eq__(self, other):
        if isinstance(other, LockedSet):
            other = other.snapshot()
        return self.snapshot() == other

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self):
        return repr(self.snapshot())

    def __le__(self, other):
        return self.snapshot() <= _plain(other)

    def __lt__(self, other):
        return self.snapshot() < _plain(other)

    def __ge__(self, other):
        return self.snapshot() >= _plain(other)

    def __gt__(self, other):
        return self.snapshot() > _plain(other)

    def __repr__(self):
        return repr(self.snapshot())

    def __or__(self, other):
        return self.snapshot() | _plain(other)

    def __and__(self, other):
        return self.snapshot() & _plain(other)

    def __sub__(self, other):
        return self.snapshot() - _plain(other)

    def __xor__(self, other):
        return self.snapshot() ^ _plain(other)

    def union(self, *others):
        return self.snapshot().union(
            *(_plain(other) for other in others))

    def intersection(self, *others):
        return self.snapshot().intersection(
            *(_plain(other) for other in others))

    def difference(self, *others):
        return self.snapshot().difference(
            *(_plain(other) for other in others))

    def symmetric_difference(self, other):
        return self.snapshot().symmetric_difference(_plain(other))

    def issubset(self, other):
        return self.snapshot().issubset(_plain(other))

    def issuperset(self, other):
        return self.snapshot().issuperset(_plain(other))

    def isdisjoint(self, other):
        return self.snapshot().isdisjoint(_plain(other))

    # -- single-item reads ------------------------------------------
    @locked
    def __contains__(self, item):
        return super().__contains__(item)

    @locked
    def __len__(self):
        return super().__len__()

    # -- mutations ----------------------------------------------------
    @locked
    def add(self, item):
        super().add(item)

    @locked
    def discard(self, item):
        super().discard(item)

    @locked
    def remove(self, item):
        super().remove(item)

    @locked
    def pop(self):
        return super().pop()

    @locked
    def clear(self):
        super().clear()

    def update(self, *others):
        others = tuple(_plain(other) for other in others)
        with self._lock:
            super().update(*others)

    def intersection_update(self, *others):
        others = tuple(_plain(other) for other in others)
        with self._lock:
            super().intersection_update(*others)

    def difference_update(self, *others):
        others = tuple(_plain(other) for other in others)
        with self._lock:
            super().difference_update(*others)

    def symmetric_difference_update(self, other):
        other = _plain(other)
        with self._lock:
            super().symmetric_difference_update(other)

    def __ior__(self, other):
        self.update(other)
        return self

    def __iand__(self, other):
        self.intersection_update(other)
        return self

    def __isub__(self, other):
        self.difference_update(other)
        return self

    def __ixor__(self, other):
        self.symmetric_difference_update(other)
        return self


def _plain(other):
    """A LockedSet argument as its snapshot; anything else as-is,
    so set methods keep raising TypeError for what sets refuse."""
    return other.snapshot() if isinstance(other, LockedSet) else other
