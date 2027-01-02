"""Hidden clients on 0.42.51, common F1 + F3.

F1: a starter stocking closed mid-way never resumed on its own --
reopening admitted the interruption and waited for a Continue
click a common reader might never find, so the shelf stayed at
27 of 49 works forever. The seeding itself was measured at ~2 s
for all 49 works; the missing piece was the resume. Since
0.42.52, opening the reader (``make_reader_server``, the door
both the CLI and the Windows launcher use) resumes a consented,
interrupted starter stocking in the background, under the same
job machinery as a fresh click, respecting removals.

F3: the reader's opening line is Portuguese only (covered by
``test_reader_startup_ux``); here the resume behaviour.
"""

import time

import pytest

from cypherlibrary import Identity, Node, starter
from cypherlibrary.reader import Reader, make_reader_server
from cypherlibrary.starter import (interrupted_stocking,
                                   note_stocking_consented,
                                   seed_starter_one)


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


@pytest.fixture
def works(monkeypatch):
    few = starter._SEED_WORKS
    monkeypatch.setattr(starter, "_starter_works", lambda: few)
    return few


def _interrupted_shelf(path, works, declined=()):
    """A shelf stocked with the first work only, its stocking
    marker standing and its consent on disk -- exactly what
    closing LIV mid-stocking leaves behind."""
    node = Node(path=path, name="resume-open-shelf")
    identity = Identity.generate()
    # The reader signs with the key file in its own shelf; seed
    # the first work under that same key so the resume verifies
    # it as already here instead of signing again.
    from cypherlibrary.identity import load_or_create_identity_file
    identity, _ = load_or_create_identity_file(path / "curator.key")
    seed_starter_one(node, identity, works[0].work_id)
    for work_id in declined:
        node.declined.add(work_id)
    node._save()
    starter._mark_stocking(node, [w.work_id for w in works])
    note_stocking_consented(node, "starter")
    assert interrupted_stocking(node) == (1, len(works))
    return identity


def _wait_for(predicate, timeout=30.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return predicate()


def test_opening_the_reader_resumes_an_interrupted_stocking(
        tmp_path, works):
    path = tmp_path / "shelf"
    _interrupted_shelf(path, works)

    node = Node(path=path, name="resume-open-shelf")
    server = make_reader_server(node, "127.0.0.1", 0,
                                  data_dir=str(path))
    try:
        reader = server.reader
        assert _wait_for(
            lambda: reader._running_stocking() is None
            and node.stats()["works_held"] == len(works)), (
            f"held={node.stats()['works_held']} of {len(works)}")
        assert interrupted_stocking(node) is None
        # No work was signed twice by the resume.
        assert node.stats()["records"] == len(works)
    finally:
        server.server_close()


def test_resume_respects_a_removed_work(tmp_path, works):
    path = tmp_path / "shelf"
    removed = works[2].work_id
    _interrupted_shelf(path, works, declined=(removed,))

    node = Node(path=path, name="resume-open-shelf")
    server = make_reader_server(node, "127.0.0.1", 0,
                                  data_dir=str(path))
    try:
        reader = server.reader
        assert _wait_for(
            lambda: reader._running_stocking() is None
            and node.stats()["works_held"] == len(works) - 1)
        assert removed in node.declined
        assert not node.has_work(removed)
    finally:
        server.server_close()


def test_no_resume_without_an_interruption(tmp_path, works):
    node = Node(path=tmp_path / "shelf", name="fresh-shelf")
    reader = Reader(node, data_dir=str(tmp_path / "shelf"))
    assert reader.resume_interrupted_stocking() is None
    assert reader._running_stocking() is None
    assert node.stats()["works_held"] == 0


def test_no_resume_for_consent_without_an_interruption(
        tmp_path, works):
    """A starter consent on disk with no interruption marker is
    a consent that never started (or already finished): the
    Continue offer stays on the shelf, and opening the reader
    starts nothing on its own. Caught by the full suite at the
    0.42.52 gate -- the resume first fired on consent alone and
    silently replaced the offer the 0.42.33 shelf promised to
    keep (test_showcase_click_keeps_pending_starter_consent)."""
    path = tmp_path / "shelf"
    node = Node(path=path, name="consent-only-shelf")
    note_stocking_consented(node, "starter")
    reader = Reader(node, data_dir=str(path))
    assert reader.resume_interrupted_stocking() is None
    assert reader._running_stocking() is None
    assert node.stats()["works_held"] == 0


def test_no_resume_for_a_one_book_consent(tmp_path, works):
    path = tmp_path / "shelf"
    node = Node(path=path, name="showcase-shelf")
    note_stocking_consented(node, "showcase")
    reader = Reader(node, data_dir=str(path))
    assert reader.resume_interrupted_stocking() is None
    assert reader._running_stocking() is None
    assert node.stats()["works_held"] == 0
