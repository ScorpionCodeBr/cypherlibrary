"""Cycle 2026-12-24 23:52 regressions.

Hidden clients on 0.40.13 (reports in the goal's hidden_files,
clients-2312-*): hurried F1 HIGH -- the open reader never
reloaded, so a book the CLI added beside it stayed invisible
until the window was reopened; hurried F2 HIGH -- a ~40 MB TXT
took ~9 s per part with zero bytes and no waiting page; common
LOW -- a too-long tag filter answered in programmer English
inside a Portuguese sentence.
"""
import time
import urllib.request

import pytest

from cypherlibrary.identity import Identity
from cypherlibrary.node import Node
from cypherlibrary.reader import Reader, _filters_from_params, serve_reader_in_thread


def _add(node, data, title, fmt="txt"):
    return node.add_work(
        data, Identity.generate(), title=title, format=fmt,
        language="pt", license="Public domain")


def test_external_change_pending_and_reload(tmp_path):
    shelf = str(tmp_path / "shelf")
    node = Node("one", path=shelf)
    _add(node, b"primeiro livro", "Livro Um")
    # This process's own saves are not an external change.
    assert node.external_change_pending() is False
    assert node.reload_from_disk() is False
    # Another process (a second node on the same folder, exactly
    # what the CLI beside an open reader is) adds a book.
    other = Node("two", path=shelf)
    rec = _add(other, b"segundo livro, adicionado por fora",
               "Livro Dois")
    assert node.external_change_pending() is True
    assert node.reload_from_disk() is True
    assert node.external_change_pending() is False
    assert node.has_work(rec.work_id)
    assert node.get_work(rec.work_id) == \
        b"segundo livro, adicionado por fora"
    titles = [r.title for r in node.records_for(rec.work_id)]
    assert titles == ["Livro Dois"]


def test_open_reader_sees_cli_added_book(tmp_path):
    shelf = str(tmp_path / "shelf")
    node = Node("reader", path=shelf)
    _add(node, b"livro inicial", "Livro Inicial")
    server, base = serve_reader_in_thread(node, data_dir=shelf)
    try:
        with urllib.request.urlopen(base + "/shelf", timeout=30) as r:
            assert "Livro Inicial" in r.read().decode()
        other = Node("cli", path=shelf)
        _add(other, b"livro que chegou pelo terminal",
             "Livro Do Terminal")
        with urllib.request.urlopen(base + "/shelf", timeout=30) as r:
            page = r.read().decode()
        assert "Livro Do Terminal" in page
        with urllib.request.urlopen(
                base + "/search?q=Terminal", timeout=30) as r:
            assert "Livro Do Terminal" in r.read().decode()
    finally:
        server.shutdown()
        server.server_close()


def test_large_text_prepares_with_waiting_page(tmp_path):
    node = Node("big", path=str(tmp_path / "shelf"))
    line = b"Uma linha comprida de um texto muito grande. " * 4 + b"\n"
    data = line * 50000  # ~9.5 MB
    assert len(data) >= 8 * 1024 * 1024
    rec = _add(node, data, "Texto Enorme")
    reader = Reader(node)
    page = reader.preparation_page(rec.work_id)
    assert page is not None
    text = page.decode()
    assert "preparing this part" in text or \
        "preparando esta parte" in text
    # The job finishes and its address answers with the part.
    deadline = time.time() + 60
    answer = None
    import re
    m = re.search(r"/preparing/([A-Za-z0-9_-]+)", text)
    assert m, text[:400]
    while time.time() < deadline:
        answer = reader.preparing_status(m.group(1))
        assert answer is not None
        if b"Uma linha comprida" in answer:
            break
        time.sleep(0.2)
    assert answer is not None and b"Uma linha comprida" in answer


def test_small_text_opens_directly(tmp_path):
    node = Node("small", path=str(tmp_path / "shelf"))
    rec = _add(node, b"texto pequeno", "Texto Pequeno")
    reader = Reader(node)
    assert reader.preparation_page(rec.work_id) is None


def test_tag_filter_too_long_speaks_portuguese():
    with pytest.raises(ValueError) as caught:
        _filters_from_params({"tag": ["x" * 2000]}, "pt-BR")
    message = str(caught.value)
    assert "etiqueta" in message
    assert "filter" not in message
