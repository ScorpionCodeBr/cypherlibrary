"""Hidden clients on 0.42.4 (comum 8.5, tecnico 8.5, apressado 9.0).

Real failures fixed in 0.42.5:

- tecnico F1 (MEDIA): the stale-progress-form fix of 0.42.4
  covered forms rendered with a save already present, but a
  form rendered BEFORE the first save carried no base fields
  at all -- with that page open, a newer save (80%) was
  rewound in silence by the stale form (80 -> 50). The form
  now carries an explicit empty base, and the stale check
  treats any save landed since as newer than that form.
- apressado F1 (MEDIA): a failed "Check for new books"
  answered with a raw transport string (urlopen error
  [SSL: WRONG_VERSION_NUMBER] ...) no ordinary reader can
  act on. Channel failures now say one plain sentence and
  never carry the raw error; on the reader's page the
  sentence is shown in the reader's language.
"""

import http.client
import re
from urllib.parse import urlencode

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.channel import (ChannelBook, ChannelError,
                                   check_channel, download_book)
from cypherlibrary.i18n import translate
from cypherlibrary.reader import Reader

TEXT = "Capítulo um.\n".encode("utf-8")
RAW = ("<urlopen error [SSL: WRONG_VERSION_NUMBER] wrong "
       "version number (_ssl.c:1000)>")


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="shelf", path=tmp_path)
    record = node.add_work(TEXT, Identity.generate(),
                           title="Biblioteca Livre", author="Autora",
                           format="txt")
    return node, record


def test_progress_form_before_first_save_carries_an_empty_base(shelf):
    node, record = shelf
    page = Reader(node)._progress_form(record.work_id)
    assert 'name="base_status" value="none"' in page
    assert 'name="base_percent" value="0"' in page
    assert 'name="base_note" value=""' in page


def test_empty_base_form_cannot_rewind_the_first_newer_save(shelf):
    node, record = shelf
    reader = Reader(node)
    reader.save_progress(record.work_id, "reading", "80",
                         "marcador novo")
    with pytest.raises(ValueError) as refused:
        reader.save_progress(record.work_id, "reading", "50",
                             "", base=("", -1, ""))
    assert "80%" in str(refused.value)
    entry = reader.reading.get(record.work_id)
    assert (entry.percent, entry.note) == (80, "marcador novo")


def test_empty_base_form_still_saves_when_nothing_landed(shelf):
    node, record = shelf
    reader = Reader(node)
    reader.save_progress(record.work_id, "reading", "50", "",
                         base=("", -1, ""))
    assert reader.reading.get(record.work_id).percent == 50


def test_http_stale_empty_base_form_is_refused(shelf):
    node, record = shelf
    server, base = serve_reader_in_thread(node)
    host = base.split("://", 1)[1]

    def call(method, path, body=None):
        conn = http.client.HTTPConnection(host, timeout=5)
        headers = ({"Content-Type": "application/x-www-form-urlencoded"}
                   if body else {})
        conn.request(method, path, body=body, headers=headers)
        reply = conn.getresponse()
        out = (reply.status, reply.read())
        conn.close()
        return out

    try:
        status, body = call("GET", f"/work/{record.work_id}")
        assert status == 200
        page = body.decode()
        field = {}
        for name in ("token", "return_to", "base_status",
                     "base_percent", "base_note"):
            match = re.search(
                rf'name="{name}" value="([^"]*)"', page)
            assert match, name
            field[name] = match.group(1)
        assert field["base_status"] == "none"
        # Another tab (same server, its own fresh form) saves
        # the first progress: 80%.
        status, body = call("GET", f"/work/{record.work_id}")
        assert status == 200
        fresh = {}
        for name in ("token", "return_to", "base_status",
                     "base_percent", "base_note"):
            fresh[name] = re.search(
                rf'name="{name}" value="([^"]*)"',
                body.decode()).group(1)
        fresh.update(status="reading", percent="80", note="novo")
        status, _body = call(
            "POST", f"/progress/{record.work_id}",
            urlencode(fresh).encode())
        assert status == 303
        field.update(status="reading", percent="50", note="")
        status, _body = call(
            "POST", f"/progress/{record.work_id}",
            urlencode(field).encode())
        assert status == 400
        assert Reader(node).reading.get(record.work_id).percent == 80
    finally:
        server.shutdown()


def _boom(url):
    raise OSError(RAW)


def test_channel_check_failure_never_shows_the_raw_error():
    with pytest.raises(ChannelError) as refused:
        check_channel("https://example.invalid/catalog.json",
                      fetcher=_boom)
    message = str(refused.value)
    assert message == ("could not reach the catalog; nothing was "
                       "downloaded — check the connection and "
                       "try again")
    for fragment in ("SSL", "urlopen", "_ssl", "WRONG_VERSION"):
        assert fragment not in message


def test_channel_download_failure_never_shows_the_raw_error(shelf):
    node, _record = shelf
    book = ChannelBook(title="Livro", author="Autora", sha256="0" * 64,
                       size=3, file="livro.txt", format="txt",
                       language="pt", year=1900, license="Public domain",
                       edition="", provenance="")
    with pytest.raises(ChannelError) as refused:
        download_book(node, Identity.generate(), book, fetcher=_boom)
    message = str(refused.value)
    # 0.42.6 (tech client on 0.42.5): the download failure now
    # raises exactly the check's sentence, word for word, so the
    # one localised entry covers both steps.
    assert message == ("could not reach the catalog; nothing was "
                       "downloaded — check the connection and "
                       "try again")
    for fragment in ("SSL", "urlopen", "_ssl", "WRONG_VERSION"):
        assert fragment not in message


def test_channel_check_sentence_translates_to_portuguese():
    assert translate("pt-BR", "could not reach the catalog; nothing "
                           "was downloaded — check the connection "
                           "and try again").startswith(
        "não deu para alcançar o catálogo")
