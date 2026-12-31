"""Cycle 1202 (0.42.20): the channel list survives a restart.

Hidden clients on 0.42.19 (confirmed by the technical and the
hurried personas) found that closing and reopening the reader
emptied the channel page: the list of new books a check had
found lived only in the reader process, so after a restart the
page was back to its starting state with no list, and only a
fresh check (about a second of network) brought it back. The
verified list is now kept beside the shelf in ``channel.json``
and read back at startup, under the same row validation the
signed catalog itself applies.
"""

import json

import pytest

from cypherlibrary import Node
from cypherlibrary.channel import (
    ChannelBook, load_channel_state, save_channel_state)
import cypherlibrary.reader as reader_module
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _pt_br(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


def _book(**overrides):
    row = {
        "title": "Livro Novo de Teste", "author": "Autora Antiga",
        "year": 1900, "language": "pt", "format": "epub",
        "size": 10, "sha256": "a" * 64,
        "edition": "Original Portuguese text",
        "license": "Public domain: author died in 1920.",
        "provenance": "Test catalog.", "file": "books/x.epub",
    }
    row.update(overrides)
    return ChannelBook(**row)


def test_save_load_roundtrip_keeps_books_and_url(tmp_path):
    books = [_book(), _book(title="Outro Livro", sha256="b" * 64,
                            file="books/y.epub")]
    save_channel_state(tmp_path, books, "https://example.invalid/a.json")
    kept = load_channel_state(tmp_path)
    assert kept is not None
    loaded, url = kept
    assert loaded == books
    assert url == "https://example.invalid/a.json"
    assert (tmp_path / "channel.json").is_file()


def test_load_refuses_absent_damaged_and_hostile_state(tmp_path):
    assert load_channel_state(tmp_path) is None
    assert load_channel_state(None) is None
    state = tmp_path / "channel.json"
    state.write_text("{not json", encoding="utf-8")
    assert load_channel_state(tmp_path) is None
    state.write_text(json.dumps({"format": "other/9", "books": []}),
                     encoding="utf-8")
    assert load_channel_state(tmp_path) is None
    # A row the signed catalog itself would refuse (here a hash
    # that is not a hash) refuses the kept list whole: no book is
    # ever invented from a damaged or planted file.
    state.write_text(json.dumps({
        "format": "cypherlibrary-channel-state/1",
        "books": [{"title": "X", "author": "Y", "year": 1900,
                   "language": "pt", "format": "epub", "size": 3,
                   "sha256": "short", "edition": "", "license": "",
                   "provenance": "", "file": "books/x.epub"}],
    }), encoding="utf-8")
    assert load_channel_state(tmp_path) is None
    # An in-memory shelf saves nothing and loads nothing.
    save_channel_state(None, [_book()])


def test_channel_list_survives_a_reader_restart(tmp_path,
                                                monkeypatch):
    book = _book()
    monkeypatch.setattr(reader_module, "check_channel",
                        lambda url: [book])
    first = Reader(Node("shelf", tmp_path))
    first.channel_check()
    assert "Livro Novo de Teste" in first.channel_page().decode()
    # Restart: a new node and a new reader over the same shelf,
    # with the network check now failing -- the page must still
    # show the list the earlier check verified.
    def _offline(url):
        raise AssertionError("no fresh check may be needed")
    monkeypatch.setattr(reader_module, "check_channel", _offline)
    reopened = Reader(Node("shelf", tmp_path))
    page = reopened.channel_page().decode()
    assert "Livro Novo de Teste" in page
    assert "1 livro novo no catálogo" in page
    # And a download asked from the kept list finds its book
    # there (the download itself is captured, not performed).
    asked = []
    monkeypatch.setattr(
        reader_module, "download_book",
        lambda node, identity, found, url: asked.append(found) or
        {"title": found.title, "work_id": "cl1-" + found.sha256,
         "size": found.size})
    report = reopened.channel_download(book.sha256)
    assert asked == [book]
    assert report["title"] == "Livro Novo de Teste"


def test_a_damaged_channel_file_starts_empty_not_broken(tmp_path):
    (tmp_path / "channel.json").write_bytes(b"\x00\xff garbage")
    reader = Reader(Node("shelf", tmp_path))
    page = reader.channel_page().decode()
    assert "Livro Novo de Teste" not in page
    assert "Verificar livros novos" in page or \
        "Check for new books" in page
