"""Hidden-client failures fixed in 0.42.6.

Real failures from the 0.42.5 hidden-client round:
(1) tech — a channel failure at the *download* step answered in
    English ("could not download 'Dom Casmurro'; ...") while the
    catalog *check* failure spoke the reader's plain sentence;
    the download must raise exactly the check's sentence, word
    for word, so the one localised entry covers both.
(2) hurried — a concurrent double click on "Download verified
    copy" for a large book fetched the bytes twice and signed
    two catalog records for one work (49 -> 51 cards for 50
    works). One book, one download in flight, one record.
"""

import hashlib
import json
import threading
import time

import pytest

@pytest.fixture(autouse=True)
def _pt_br(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")

from cypherlibrary import Identity, Node
from cypherlibrary.channel import (
    ChannelError, build_catalog, check_channel, download_book)


def _catalog(identity, data=b"um livro grande de teste " * 4000):
    row = {
        "title": "Livro de Teste 0426", "author": "Autora Antiga",
        "year": 1900, "language": "pt", "format": "txt",
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "edition": "Original Portuguese text",
        "license": "Public domain: author died in 1920.",
        "provenance": "Test catalog.",
        "file": "books/livro-teste.txt",
    }
    return build_catalog([row], identity, 1_700_000_000), data


def _books(identity, catalog):
    return check_channel(
        "https://example.invalid/acervo.json",
        identity.public_key_hex,
        fetcher=lambda url: json.dumps(catalog).encode())


def test_download_failure_speaks_the_check_sentence(tmp_path):
    identity = Identity.generate()
    catalog, _data = _catalog(identity)
    books = _books(identity, catalog)

    def dead(url):
        raise OSError("ssl WRONG_VERSION_NUMBER raw transport text")

    with pytest.raises(ChannelError) as check_err:
        check_channel("https://example.invalid/acervo.json",
                      identity.public_key_hex, fetcher=dead)
    node = Node(str(tmp_path))
    with pytest.raises(ChannelError) as dl_err:
        download_book(node, Identity.generate(), books[0],
                      "https://example.invalid/acervo.json",
                      fetcher=dead)
    # One failure, one sentence — exactly the check's words.
    assert str(dl_err.value) == str(check_err.value)
    assert "WRONG_VERSION" not in str(dl_err.value)
    assert "ssl" not in str(dl_err.value)
    assert node.records == {}


def test_second_download_of_held_book_fetches_nothing(tmp_path):
    identity = Identity.generate()
    catalog, data = _catalog(identity)
    books = _books(identity, catalog)
    node = Node(str(tmp_path))
    calls = []

    def fetch(url):
        calls.append(url)
        return data

    first = download_book(node, Identity.generate(), books[0],
                          "https://example.invalid/acervo.json",
                          fetcher=fetch)
    second = download_book(node, Identity.generate(), books[0],
                           "https://example.invalid/acervo.json",
                           fetcher=fetch)
    assert calls == [calls[0]] and len(calls) == 1
    assert second["already_held"] is True
    assert second["work_id"] == first["work_id"]
    assert len([r for r in node.records.values()
                if r.work_id == first["work_id"]]) == 1


def test_concurrent_double_click_downloads_once(tmp_path):
    identity = Identity.generate()
    catalog, data = _catalog(identity)
    books = _books(identity, catalog)
    node = Node(str(tmp_path))
    calls = []
    guard = threading.Lock()

    def slow_fetch(url):
        with guard:
            calls.append(url)
        time.sleep(0.3)
        return data

    reports, errors = [], []

    def click():
        try:
            reports.append(download_book(
                node, Identity.generate(), books[0],
                "https://example.invalid/acervo.json",
                fetcher=slow_fetch))
        except Exception as exc:  # pragma: no cover - failure path
            errors.append(exc)

    threads = [threading.Thread(target=click) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert len(calls) == 1, "the bytes were fetched twice"
    assert len(reports) == 2
    assert {r["work_id"] for r in reports} == {reports[0]["work_id"]}
    assert len([r for r in node.records.values()
                if r.work_id == reports[0]["work_id"]]) == 1
    assert node.get_work(reports[0]["work_id"]) == data
