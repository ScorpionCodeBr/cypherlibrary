"""Revisiting a finished stocking's address (hidden client,
2026-12-24): the gone-step page said "nothing was done now, use
the button again" even when the stocking had succeeded and the
shelf was full -- a lie about a success, pointing at a button
the home page no longer shows. When nothing is left to stock,
the page now says the shelf is already stocked; a shelf still
missing works keeps the old try-again page.
"""

import pytest

from cypherlibrary import Node
from cypherlibrary.reader import Reader
from cypherlibrary.starter import starter_stocking_needed


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def test_gone_page_on_a_virgin_shelf_keeps_try_again(tmp_path):
    reader = Reader(Node(path=str(tmp_path / "shelf"), name="s"))
    assert starter_stocking_needed(
        reader.node, reader._own_curator_key())
    page = reader.stocking_step_gone_page().decode()
    assert "Este passo não vale mais" in page


def test_gone_page_after_stocking_says_already_stocked(tmp_path):
    reader = Reader(Node(path=str(tmp_path / "shelf"), name="s"))
    reader.seed_starter_works()
    assert not starter_stocking_needed(
        reader.node, reader._own_curator_key())
    page = reader.stocking_step_gone_page().decode()
    assert "Sua prateleira já está abastecida" in page
    assert "nada foi feito agora" not in page
