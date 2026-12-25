"""A stocking must not starve every other signing on the shelf
(hidden clients on 0.42.9, hurried persona, MEDIUM-HIGH).

Reproduced on the exact 0.42.9 artifact: the hurried reader
started the starter stocking and, while it ran, asked the channel
for the smallest book it offered (79.5 KB). The book took over
five minutes to land; the same book on an idle shelf lands in
about two seconds. Cause: the reader held its one add lock
across the whole seeding, and a channel download takes that
same lock, so the download waited behind every starter work
instead of landing between two of them.

Now the seeding takes the caller's lock as a per-work guard --
entered around each work's change and around the collection
step, released between works -- so another signing lands in a
gap. Inside one work nothing changed: same mutations, same
saves, same order, and a re-run is still idempotent.
"""

import threading

from cypherlibrary import Identity, Node, seed_starter
from cypherlibrary.reader import Reader
from cypherlibrary.starter import STARTER_WORKS


def test_guard_is_released_between_works_and_reentered():
    lock = threading.Lock()
    entries = []

    def guard():
        entries.append(1)
        return lock

    free_at_progress = []

    def progress(done, total, current):
        # Between two works the guard must be free: another
        # signing (a channel download) can take it here.
        got = lock.acquire(blocking=False)
        free_at_progress.append(got)
        if got:
            lock.release()

    node = Node("guarded-shelf")
    report = seed_starter(node, Identity.generate(),
                          progress=progress, guard=guard)
    assert report["added"] == len(STARTER_WORKS) == 49
    assert free_at_progress and all(free_at_progress)
    # One entry per changed work plus the collection step --
    # never a single entry spanning the whole stocking.
    assert len(entries) >= 10


def test_guard_none_keeps_plain_seeding():
    node = Node("unguarded-shelf")
    identity = Identity.generate()
    report = seed_starter(node, identity)
    assert report["added"] == 49
    again = seed_starter(node, identity)
    assert again["added"] == 0 and again["already"] == 49


def test_reader_stocking_frees_the_add_lock_between_works():
    reader = Reader(Node(name="interleave-shelf"))
    outcome = {}

    def try_take_lock():
        got = reader._add_lock.acquire(timeout=10)
        outcome["got"] = got
        if got:
            reader._add_lock.release()

    tried = []

    def progress(done, total, current):
        if done >= 1 and not tried:
            tried.append(1)
            taker = threading.Thread(target=try_take_lock)
            taker.start()
            taker.join(15)
            assert not taker.is_alive()

    report = reader.seed_starter_works(progress=progress)
    assert report["added"] == 49
    assert tried and outcome.get("got") is True
