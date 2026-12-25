"""Cycle 0032: a stocking consented to, then closed before the
first work was ready, is admitted on reopening.

Hidden clients on 0.40.15 (common F1): closing the reader in the
first seconds -- after the click, while the waiting page still
said "starting, checking" -- reopened on a plain empty shelf with
no word that anything had been interrupted, while closing a
minute later (works already shelved) was admitted with its real
count. The step carrying the consent lived only in the reader's
memory, and the interruption marker is written only once work
begins, so the whole window between click and first work was
invisible. The consent now also lives on disk (an admission,
never a capability: it carries no step name), and reopening
admits it in words that quote no count, because none exists yet.
"""

import pytest

from cypherlibrary import Node
from cypherlibrary.reader import Reader
from cypherlibrary.starter import (clear_stocking_consented,
                                   note_stocking_consented,
                                   stocking_consented)


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)


def make_reader(tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    return shelf, Reader(node)


def test_consented_round_trip_and_clear(tmp_path):
    shelf, reader = make_reader(tmp_path)
    assert stocking_consented(reader.node) is None
    note_stocking_consented(reader.node, "starter")
    assert stocking_consented(reader.node) == "starter"
    clear_stocking_consented(reader.node)
    assert stocking_consented(reader.node) is None


def test_consented_ignores_unknown_actions_and_corruption(tmp_path):
    shelf, reader = make_reader(tmp_path)
    note_stocking_consented(reader.node, "sync-the-world")
    assert stocking_consented(reader.node) is None
    marker = shelf / "stocking-consented.json"
    for content in ("null", "7", '"x"', "{}", '{"action": 9}',
                    '{"action": "starter", "works": [1, 2'):
        marker.write_text(content, encoding="utf-8")
        assert stocking_consented(reader.node) is None, content


def test_waiting_page_mints_the_consent_on_disk(tmp_path):
    shelf, reader = make_reader(tmp_path)
    reader.stocking_page("starter")
    assert stocking_consented(reader.node) == "starter"
    assert (shelf / "stocking-consented.json").is_file()


def test_reopening_admits_an_interruption_before_the_first_work(
        tmp_path):
    shelf, reader = make_reader(tmp_path)
    reader.stocking_page("starter")
    # A new reader over the same shelf: the process that took the
    # click is gone, its in-memory step with it.
    reopened = Reader(Node("shelf", path=shelf))
    strip = reopened._stocking_strip()
    assert "foi interrompido" in strip
    assert "antes de a primeira obra ficar pronta" in strip
    assert "Continuar" in strip or "continuar" in strip


def test_no_admission_once_the_shelf_is_stocked(tmp_path):
    shelf, reader = make_reader(tmp_path)
    reader.seed_starter_works()
    note_stocking_consented(reader.node, "starter")
    reopened = Reader(Node("shelf", path=shelf))
    assert reopened._stocking_strip() == ""


def test_a_finished_stocking_clears_the_consent(tmp_path):
    shelf, reader = make_reader(tmp_path)
    reader.stocking_page("starter")
    assert stocking_consented(reader.node) == "starter"
    reader.seed_starter_works()
    assert stocking_consented(reader.node) is None
