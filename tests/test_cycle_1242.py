"""Cycle 2026-12-25 12:42 — the empty first screen said the same
honest facts over and over (hidden clients on 0.42.12/0.42.13:
the signing warning in three wordings, "nothing leaves this
computer" four times, ~810 words before a first book). The
first-run guide now states each fact once in the open and once
in its folded detail; the starter form keeps its own full
detail on the other doors that offer it (help, empty search).
"""
import re

from cypherlibrary.node import Node
from cypherlibrary.reader import Reader


def _reader(tmp_path):
    return Reader(Node(name=str(tmp_path / "shelf")))


def _text(html):
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text)


def test_empty_home_signing_fact_not_tripled(tmp_path):
    page = _reader(tmp_path).home().decode("utf-8", "replace")
    text = _text(page)
    # The full honest detail stands once, folded, before the
    # button (the form's own copy); the guide no longer adds a
    # second folded copy of it after the button.
    assert text.count("One honest detail before the click") == 1
    assert text.count("The honest detail, in full") == 1


def test_empty_home_no_verbatim_starter_repeat(tmp_path):
    page = _reader(tmp_path).home().decode("utf-8", "replace")
    text = _text(page)
    # The old folded paragraph repeated the visible lead almost
    # word for word (classics, one click, offline, no network).
    assert "Start with the starter works that come" not in text
    assert text.count("ready to read offline") <= 1


def test_starter_form_elsewhere_keeps_full_detail(tmp_path):
    reader = _reader(tmp_path)
    form = reader._starter_form()
    assert "The honest detail, in full" in form
    assert "One honest detail before the click" in form
    compact = reader._starter_form(compact=True)
    assert "The honest detail, in full" not in compact
    assert "Their catalog records are signed" in compact
