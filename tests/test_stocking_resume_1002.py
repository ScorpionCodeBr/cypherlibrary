"""Resuming an interrupted stocking never signs a work twice
(hidden clients 2026-12-18: a process killed mid-stocking left
the work being shelved with a signed record and no readable
copy, and continuing signed a second record for the same work
under the same key -- 43 catalog records for 42 works, for good,
and a duplicate that would one day travel the network).

The kill here is at the level that produced it, without a fragile
real SIGKILL: a save writes the state files (records first) and
the chunk files last, so refusing the chunk write of the third
work leaves exactly what dying mid-save leaves -- the signed
record and manifest on disk, the bytes missing, the interruption
marker standing. The starter list is shortened to the works
written for LIV itself; everything else -- seeding, saving,
reloading, resuming -- is the real code.
"""

import dataclasses
import re
import threading
import time

import pytest

from cypherlibrary import Identity, Node, node as node_module, starter
from cypherlibrary.reader import Reader
from cypherlibrary.starter import interrupted_stocking, seed_starter


class _Killed(Exception):
    pass


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


@pytest.fixture
def works(monkeypatch):
    few = starter._SEED_WORKS
    monkeypatch.setattr(starter, "_starter_works", lambda: few)
    return few


def _kill_mid_save(path, identity, at=2):
    """Seed, dying in the save of the work after ``at`` ready ones:
    its record lands, its chunks never do."""
    node = Node(path=path, name="resume-shelf")
    real_write = node_module.write_state_bytes
    armed = []

    def write(target, data):
        if armed:
            raise _Killed
        return real_write(target, data)

    def progress(done, total, title):
        if done == at and title:
            armed.append(title)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(node_module, "write_state_bytes", write)
        with pytest.raises(_Killed):
            seed_starter(node, identity, respect_declined=True,
                         progress=progress)


def _later_than(created_at):
    """Records have one-second grain; a real resume happens later,
    which is exactly when the duplicate used to get its own ID."""
    while int(time.time()) <= created_at:
        time.sleep(0.05)


def test_resume_completes_the_interrupted_work_under_its_own_record(
        tmp_path, works):
    path = tmp_path / "shelf"
    identity = Identity.generate()
    _kill_mid_save(path, identity)
    hurt = works[2]

    again = Node(path=path, name="resume-shelf")
    assert interrupted_stocking(again) == (2, len(works))
    (record,) = again.records_for(hurt.work_id)
    assert not again.has_work(hurt.work_id)  # catalogued, unreadable

    # The admission says that honestly, instead of claiming what
    # arrived is all readable.
    strip = Reader(again)._stocking_strip()
    assert "foi interrompido" in strip
    assert "pode estar incompleta" in strip
    assert "ficou guardado e legível" not in strip

    _later_than(record.created_at)
    report = seed_starter(again, identity, respect_declined=True)

    # The bytes were completed under the record already signed:
    # same record, no second signature, and the final count is
    # the real works.
    (kept,) = again.records_for(hurt.work_id)
    assert kept.record_id == record.record_id
    assert again.get_work(hurt.work_id) == hurt.data
    assert hurt.work_id in again.pinned
    assert report["already"] == 2
    assert report["added"] == len(works) - 2
    stats = again.stats()
    assert stats["records"] == len(works)
    assert stats["works_held"] == len(works)
    assert interrupted_stocking(again) is None

    # And it stays that way on disk and on a further run.
    third = Node(path=path, name="resume-shelf")
    assert third.stats()["records"] == len(works)
    assert seed_starter(third, identity,
                        respect_declined=True)["added"] == 0
    assert third.stats()["records"] == len(works)


def test_a_duplicate_already_signed_is_kept_and_never_grows_a_third(
        tmp_path, works):
    # A shelf the old resume already hurt: two signed records for
    # one work under this key, the copy still incomplete. A signed
    # record is not rewritten or silently erased here -- the count
    # stays truthful -- but continuing completes the bytes and
    # signs nothing more.
    path = tmp_path / "shelf"
    identity = Identity.generate()
    _kill_mid_save(path, identity)
    hurt = works[2]
    node = Node(path=path, name="resume-shelf")
    (record,) = node.records_for(hurt.work_id)
    twin = dataclasses.replace(
        record, created_at=record.created_at + 100,
        signature="").sign_with(identity)
    node.records[twin.record_id] = twin
    node._save()

    again = Node(path=path, name="resume-shelf")
    _later_than(record.created_at)
    seed_starter(again, identity, respect_declined=True)
    assert {r.record_id for r in again.records_for(hurt.work_id)} == {
        record.record_id, twin.record_id}
    assert again.get_work(hurt.work_id) == hurt.data
    assert again.stats()["records"] == len(works) + 1
    assert again.stats()["works_held"] == len(works)


def test_elapsed_time_is_shown_from_the_start_and_names_this_run(
        monkeypatch):
    # The state page used to hide the elapsed time for its first
    # seconds, and "started" never said whether a resumed stocking
    # meant the first attempt or this one. It is this run's clock,
    # said so, from the first page.
    release = threading.Event()

    def slow(self, progress=None):
        progress(2, 4, "Dom Casmurro")
        assert release.wait(30)
        return {"skipped_removed": 0}

    monkeypatch.setattr(Reader, "seed_starter_works", slow)
    reader = Reader(Node(name="resume-elapsed"))
    page = reader.stocking_page("starter").decode()
    step = re.search(r'url=(/stocking/[^"]+)', page).group(1)
    name = step.removeprefix("/stocking/")
    try:
        reader.stocking_status(name)  # claims and starts
        for _ in range(100):
            if reader._stocking_jobs[name].get("total"):
                break
            time.sleep(0.02)
        state = reader.stocking_status(name)[1].decode()
        assert re.search(r"Desta vez, começou há \d+ segundos?\.",
                         state)
    finally:
        release.set()
