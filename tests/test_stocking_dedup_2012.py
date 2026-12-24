"""Repeated stocking clicks are one stocking (hidden clients,
2026-12-24, on 0.40.8; fixed in this cycle).

Reproduced by two personas at once: the common reader's repeated
clicks each minted a fresh ``/stocking/<name>`` waiting address
(all of them live, one job underneath by luck of timing), and
the hurried reader's three simultaneous POSTs started three
distinct jobs over one shelf -- three waiting pages reloading
themselves, three "started N seconds ago" clocks, the same work
done up to three times. The book-preparation flow already
deduplicated the same triple click; the stocking did not.

Now the consent is deduplicated at both ends: the waiting page
for a repeated click points at the step or running job that
click already set in motion (same action only -- a showcase
stocking is not a starter stocking), and two distinct consented
steps claimed in the same breath share the one running job
instead of starting a second thread over the same shelf.

The waiting page's count is reconciled too: it and the shelf
strip now read the held count from the stocking marker and the
shelf itself -- the same source the shelf header counts -- so
one page no longer says "34 works held here" and "33 of 48
ready" at the same time (common persona, F3).

And the state page's automatic reload is five seconds, not
fifteen: a whole stocking measured 6-9 seconds, so fifteen hid
the progress for the entire wait (common persona, F1, MEDIUM).
The accessibility mitigations are unchanged -- the count takes
the focus, updating by hand is prominent, and a page that never
reloads by itself is one link away.
"""

import re
import threading
import time

import pytest

from cypherlibrary import Node
from cypherlibrary.reader import Reader
from cypherlibrary.work import split_work, work_id_for


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _step_name(page: str) -> str:
    return re.search(r'url=(/stocking/[^\"]+)', page).group(1) \
        .removeprefix("/stocking/")


def _blocking_seed(calls, release):
    def slow(self, progress=None):
        calls.append(1)
        progress(2, 4, "Dom Casmurro")
        assert release.wait(30)
        return {"skipped_removed": 0}
    return slow


def _wait_finished(reader, name):
    for _ in range(200):
        with reader._stocking_lock:
            job = reader._stocking_jobs.get(name)
            done = job is not None and job["result"] is not None
        if done:
            return
        time.sleep(0.02)
    raise AssertionError("stocking job never finished")


def test_repeated_clicks_share_one_step_and_one_job(monkeypatch):
    release = threading.Event()
    calls = []
    monkeypatch.setattr(
        Reader, "seed_starter_works", _blocking_seed(calls, release))
    reader = Reader(Node(name="dedup-clicks"))
    try:
        first = _step_name(reader.stocking_page("starter").decode())
        # The double/triple click: every later waiting page points
        # at the very step the first click already consented to.
        for _ in range(2):
            again = _step_name(
                reader.stocking_page("starter").decode())
            assert again == first
        state = reader.stocking_status(first)
        assert state is not None and state[0] == "page"
        # A click while the job runs lands on the job's own
        # address, not on a new step.
        while_running = _step_name(
            reader.stocking_page("starter").decode())
        assert while_running == first
        # A different action is a different consent: it keeps its
        # own step instead of riding the starter job.
        other = _step_name(reader.stocking_page("showcase").decode())
        assert other != first
    finally:
        release.set()
    _wait_finished(reader, first)
    assert reader.stocking_status(first) == \
        ("redirect", "/shelf?starter=1")
    assert len(calls) == 1


def test_two_steps_claimed_together_share_one_job(monkeypatch):
    release = threading.Event()
    calls = []
    monkeypatch.setattr(
        Reader, "seed_starter_works", _blocking_seed(calls, release))
    reader = Reader(Node(name="dedup-claims"))
    # Two consented steps for the same action, as a race between
    # clicks could mint before the waiting-page dedup existed.
    now = time.monotonic()
    with reader._stocking_lock:
        reader._stocking_steps["a" * 40] = ("starter", now + 600)
        reader._stocking_steps["b" * 40] = ("starter", now + 600)
    try:
        one = reader.stocking_status("a" * 40)
        two = reader.stocking_status("b" * 40)
        assert one is not None and one[0] == "page"
        assert two is not None and two[0] == "page"
        with reader._stocking_lock:
            jobs = {id(job) for job in reader._stocking_jobs.values()}
        assert len(jobs) == 1
    finally:
        release.set()
    _wait_finished(reader, "a" * 40)
    assert reader.stocking_status("a" * 40) == \
        ("redirect", "/shelf?starter=1")
    assert len(calls) == 1


def test_live_count_reads_the_shelf_not_the_progress_lag(tmp_path):
    node = Node(path=tmp_path / "shelf", name="live-count")
    planned = []
    for index in range(4):
        data = f"obra {index}".encode() * 10
        manifest, chunks = split_work(data)
        planned.append(manifest.work_id)
        if index < 3:  # three held, the fourth not yet
            node.manifests[manifest.work_id] = manifest
            node.chunks.update(chunks)
    from cypherlibrary.starter import _mark_stocking
    _mark_stocking(node, planned)
    reader = Reader(node)
    job = {"done": 2, "total": 4, "current": "", "result": None,
           "finished": 0.0, "started": time.monotonic(),
           "action": "starter"}
    # Progress still says 2 (it lands a breath after the bytes),
    # but the shelf itself -- the header's own source -- holds 3.
    assert reader._stocking_live_count(job) == (3, 4)
    page = reader._stocking_state_page("x" * 40, job).decode()
    assert "3 de 4" in page
