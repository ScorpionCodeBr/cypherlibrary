"""Hidden-client failures fixed in 0.42.9.

The 0.42.8 hidden-client round graded the published exact
artifact common 8.5 / hurried 8.0 / tech 9.0, with one MEDIUM
and two new LOW findings:

(1) MEDIUM (hurried): downloading a channel book was the one
    slow path with no state page -- the POST answered nothing
    until the whole book arrived (7.7 silent seconds for a
    16 MB book), and a double click waited it all out again
    and then claimed the same fresh success. The download now
    runs as a background job behind a waiting page that says
    the real elapsed time; a second click on the same book
    joins the same job; a click after the book is held says an
    earlier click already did the work.

(2) N1 (tech, LOW): for an unreadable ``reading.json`` the
    repair report said "deleting it is safe", against the
    doctor's advice on the same file -- opening LIV keeps the
    damaged original aside under a dated name and brings back
    the records that still check out, so deleting first would
    destroy the recovery's source. Repair now gives the
    doctor's advice for that one file.

(3) N2 (tech, LOW): a marked chapter title with no final
    punctuation gained its full stop on the reading page but
    not on the record page. Every surface now renders the
    stopped-place sentence through the one rule.
"""

import hashlib
import http.client
import json
import re
import time
from urllib.parse import urlencode

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary import reader as reader_module
from cypherlibrary.channel import ChannelBook, download_book
from cypherlibrary.reader import Reader
from cypherlibrary.repair import repair_shelf


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


DATA = b"um livro do canal, byte a byte\n" * 30
SHA = hashlib.sha256(DATA).hexdigest()
BOOK = ChannelBook(
    title="Livro do Canal", author="Autora Antiga", year=1900,
    language="pt", format="txt", size=len(DATA), sha256=SHA,
    edition="", license="Public domain", provenance="Test catalog.",
    file="books/livro-do-canal.txt")


def _slow_download(node, identity, book, catalog_url,
                   _real=download_book):
    time.sleep(1.2)
    return _real(node, identity, book, catalog_url,
                 fetcher=lambda url: DATA)


@pytest.fixture()
def channel_server(tmp_path, monkeypatch):
    node = Node(name="canal", path=tmp_path / "shelf")
    monkeypatch.setattr(reader_module, "check_channel",
                        lambda url: [BOOK])
    monkeypatch.setattr(reader_module, "download_book",
                        _slow_download)
    server, base = serve_reader_in_thread(node)
    yield node, base
    server.shutdown()


def _call(base, method, path, body=None):
    host = base.split("://", 1)[1]
    conn = http.client.HTTPConnection(host, timeout=30)
    headers = ({"Content-Type": "application/x-www-form-urlencoded"}
               if body is not None else {})
    conn.request(method, path, body=body, headers=headers)
    response = conn.getresponse()
    text = response.read().decode("utf-8")
    conn.close()
    return response.status, text


def _token(base):
    _status, home = _call(base, "GET", "/channel")
    match = re.search(r'name="token" value="([^"]+)"', home)
    assert match
    return match.group(1)


def _download_form(base, sha=SHA):
    return urlencode({"token": _token(base), "sha256": sha}).encode()


def test_download_answers_at_once_with_a_waiting_page(channel_server):
    node, base = channel_server
    started = time.monotonic()
    status, page = _call(base, "POST", "/channel/download",
                         _download_form(base))
    elapsed = time.monotonic() - started
    assert status == 200
    # The download itself takes 1.2 s in the worker; the click
    # is answered long before it, with words, not silence.
    assert elapsed < 1.0
    assert "está baixando este livro" in page
    assert "Começou há" in page
    match = re.search(r"/channel/downloading/([A-Za-z0-9_-]+)", page)
    assert match
    # The job's own address is the ending: poll it until the
    # book lands, verified, exactly once.
    deadline = time.monotonic() + 15
    ending = ""
    while time.monotonic() < deadline:
        status, ending = _call(
            base, "GET", f"/channel/downloading/{match.group(1)}")
        if "já está na sua prateleira" in ending:
            break
        time.sleep(0.2)
    assert status == 200
    assert "Livro do Canal já está na sua prateleira" in ending
    assert node.has_work(f"cl1-{SHA}")
    assert len([r for r in node.records.values()
                if r.work_id == f"cl1-{SHA}"]) == 1


def test_double_click_joins_the_same_download(channel_server):
    node, base = channel_server
    _status, first = _call(base, "POST", "/channel/download",
                           _download_form(base))
    _status, second = _call(base, "POST", "/channel/download",
                            _download_form(base))
    names = [re.search(r"/channel/downloading/([A-Za-z0-9_-]+)", page)
             for page in (first, second)]
    assert all(names)
    assert names[0].group(1) == names[1].group(1)


def test_click_after_the_book_is_held_says_so(channel_server):
    node, base = channel_server
    _status, page = _call(base, "POST", "/channel/download",
                          _download_form(base))
    name = re.search(r"/channel/downloading/([A-Za-z0-9_-]+)",
                     page).group(1)
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and not node.has_work(f"cl1-{SHA}"):
        _call(base, "GET", f"/channel/downloading/{name}")
        time.sleep(0.2)
    assert node.has_work(f"cl1-{SHA}")
    status, page = _call(base, "POST", "/channel/download",
                         _download_form(base))
    assert status == 200
    assert "já estava na sua prateleira" in page
    assert "/channel/downloading/" not in page


def test_download_of_an_unlisted_book_is_refused_plainly(channel_server):
    _node, base = channel_server
    status, page = _call(base, "POST", "/channel/download",
                         _download_form(base, sha="0" * 64))
    assert status == 400
    assert "não está no catálogo assinado" in page or \
        "check again" in page or "Verifique" in page


def test_invented_download_address_gets_the_honest_page(channel_server):
    _node, base = channel_server
    status, page = _call(base, "GET",
                         "/channel/downloading/" + "a" * 43)
    assert status == 400
    assert "não conta mais" in page
    status, _page = _call(base, "GET", "/channel/downloading/x")
    assert status == 404


def test_failed_download_ends_the_waiting_page(channel_server,
                                                monkeypatch):
    def _refuse(node, identity, book, catalog_url):
        from cypherlibrary.channel import ChannelError
        raise ChannelError(
            "could not reach the catalog; nothing was "
            "downloaded — check the connection and try again")
    monkeypatch.setattr(reader_module, "download_book", _refuse)
    _status, page = _call(channel_server[1], "POST",
                          "/channel/download",
                          _download_form(channel_server[1]))
    name = re.search(r"/channel/downloading/([A-Za-z0-9_-]+)",
                     page).group(1)
    deadline = time.monotonic() + 15
    ending = ""
    while time.monotonic() < deadline:
        status, ending = _call(channel_server[1], "GET",
                               f"/channel/downloading/{name}")
        if "não deu para alcançar o catálogo" in ending:
            break
        time.sleep(0.2)
    assert status == 200
    assert "não deu para alcançar o catálogo" in ending


# -- N1: repair's advice on an unreadable reading.json ---------

def _shelf(tmp_path):
    node = Node(path=tmp_path / "shelf", name="n1-repair")
    node.add_work(b"a small original work\n" * 40,
                  Identity.generate(), title="Repair Book",
                  author="Ana Autora", format="txt",
                  license="Public domain")
    return tmp_path / "shelf"


def test_repair_no_longer_calls_deleting_reading_safe(tmp_path):
    shelf = _shelf(tmp_path)
    (shelf / "reading.json").write_text(
        '[{"work_id": "cl1-', encoding="utf-8")  # truncated
    report = repair_shelf(shelf)
    skipped = {item.path: item.reason for item in report.skipped}
    assert "reading.json" in skipped
    assert "do not delete it" in skipped["reading.json"]
    assert "reading.json.damaged-" in skipped["reading.json"]
    assert "deleting it is safe" not in skipped["reading.json"]


def test_repair_still_calls_other_derived_files_disposable(tmp_path):
    shelf = _shelf(tmp_path)
    (shelf / "display.json").write_text("{truncated", encoding="utf-8")
    report = repair_shelf(shelf)
    skipped = {item.path: item.reason for item in report.skipped}
    assert "display.json" in skipped
    assert "deleting it is safe" in skipped["display.json"]


# -- N2: the stopped place, one punctuation rule everywhere ----

def _reader_with_bare_place():
    node = Node(name="n2-lugar")
    record = node.add_work(
        ("Capitulo um. " * 40).encode(), Identity.generate(),
        title="Livro em Andamento", author="Ana Autora",
        format="txt", license="Public domain")
    reader = Reader(node)
    reader.reading.set(record.work_id, "reading", 42,
                       place="titulo-4", place_label="Capítulo Quatro")
    return reader, record


def test_bare_place_gains_one_stop_on_the_work_page():
    reader, record = _reader_with_bare_place()
    html = reader.work_page(record.work_id).decode("utf-8")
    assert html.count("Você parou em: Capítulo Quatro.") == 1
    assert "Quatro.." not in html


def test_bare_place_reads_the_same_on_the_reading_page():
    reader, record = _reader_with_bare_place()
    page = reader.read_page(record.work_id).decode("utf-8")
    assert page.count("Você parou em: Capítulo Quatro.") == 1
    assert "Quatro.." not in page


def test_bare_place_reads_the_same_on_the_shelf_card():
    reader, record = _reader_with_bare_place()
    html = reader.home().decode("utf-8")
    assert "Você parou em: Capítulo Quatro." in html
    assert "Quatro.." not in html
