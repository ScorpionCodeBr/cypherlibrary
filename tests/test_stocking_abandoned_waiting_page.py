"""Leaving the waiting page must not abandon a consented stocking
(hidden clients, 2026-12-24, hurried persona, F1 HIGH on 0.40.0).

The stocking only started when the waiting page's own refresh
claimed the consented step, so a reader who clicked "put the
starter works on my shelf" and immediately clicked through to
the shelf left the work unstarted forever: 180 seconds of an
empty shelf, no banner, no way back named anywhere. The consent
was already given by the token-guarded click; landing on the
shelf (or the showcase) now claims the waiting step, starts the
work in the background, and shows it running with the way back
to its state page. Claiming stays exactly once: no landing
restarts a stocking that is running or already landed.
"""

import re
import threading
import time

import pytest

from cypherlibrary import Node
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _step_name(page: str) -> str:
    return re.search(r'url=(/stocking/[^\"]+)', page).group(1) \
        .removeprefix("/stocking/")


def test_landing_on_the_shelf_starts_the_waiting_stocking(
        monkeypatch):
    release = threading.Event()
    calls = []

    def slow(self, progress=None):
        calls.append(1)
        progress(2, 4, "Dom Casmurro")
        assert release.wait(30)
        return {"skipped_removed": 0}

    monkeypatch.setattr(Reader, "seed_starter_works", slow)
    reader = Reader(Node(name="abandoned-waiting-page"))
    page = reader.stocking_page("starter").decode()
    name = _step_name(page)
    try:
        # The hurried reader never waits for the refresh: they
        # land on the shelf instead. That landing alone starts
        # the consented work and says so, with the way back.
        shelf = reader.home().decode()
        assert "As obras iniciais estão sendo colocadas" in shelf
        assert "2 de 4" in shelf
        assert f'href="/stocking/{name}"' in shelf
        # A second landing does not start it again.
        reader.home()
        assert len(calls) == 1
        # The state page still owns the landing, exactly once.
        state = reader.stocking_status(name)
        assert state is not None and state[0] == "page"
    finally:
        release.set()
    for _ in range(100):
        with reader._stocking_lock:
            job = reader._stocking_jobs.get(name)
            done = job is not None and job["result"] is not None
        if done:
            break
        time.sleep(0.02)
    assert done
    assert reader.stocking_status(name) == \
        ("redirect", "/shelf?starter=1")
    assert len(calls) == 1


def test_no_waiting_step_no_stocking_from_a_landing(monkeypatch):
    calls = []

    def slow(self, progress=None):
        calls.append(1)
        return {"skipped_removed": 0}

    monkeypatch.setattr(Reader, "seed_starter_works", slow)
    reader = Reader(Node(name="no-waiting-step"))
    shelf = reader.home().decode()
    assert "estão sendo colocadas" not in shelf
    assert calls == []
