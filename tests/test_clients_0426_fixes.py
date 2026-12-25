"""Hidden-client failures fixed in 0.42.7.

The 0.42.6 hidden-client round found no new high or medium
failure; what held the common client's grade down was F2, the
same count/progress sentences repeated on one page:

(1) the stocking and full-text waiting pages carried the count
    in words twice -- in the strip and again as the ``<progress>``
    element's fallback text, where text extraction and screen
    readers meet it a second time;
(2) the reading page stated the saved progress twice (the strip
    at the top and the line above the progress form at the end)
    and printed the chapter form's whole explanation twice --
    "kept only on this machine" three times on one page.

Now each sentence is said once per page: the bar carries only
its value/max, the reading page's end form drops the line the
strip already said (the work page, which has no strip, keeps
it), and the end chapter form keeps the form but not the
repeated explanation.
"""

import http.client
import re
import threading
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.reader import Reader

from test_app_reading_027 import SOURCE_BOOK


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _request(base, method, path, fields=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=60)
    body = (urllib.parse.urlencode(fields)
            if fields is not None else None)
    conn.request(method, path, body=body, headers=(
        {"Content-Type": "application/x-www-form-urlencoded"}
        if body is not None else {}))
    response = conn.getresponse()
    text = response.read().decode("utf-8", "replace")
    headers = dict(response.getheaders())
    conn.close()
    return response.status, headers, text


def _token(page):
    return re.search(r'name="token" value="([0-9a-f]+)"', page).group(1)


def test_stocking_count_is_said_once(tmp_path, monkeypatch):
    release = threading.Event()

    def slow(self, progress=None):
        progress(12, 41, "Dom Casmurro")
        assert release.wait(30)
        return {"skipped_removed": 0}

    monkeypatch.setattr(Reader, "seed_starter_works", slow)
    node = Node(path=tmp_path / "shelf", name="f2-stocking")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        status, _, waiting = _request(
            base, "POST", "/starter-works", {"token": _token(home)})
        assert status == 200
        step = re.search(r'http-equiv="refresh" content="\d+; '
                         r'url=([^"]+)"', waiting).group(1)
        page = ""
        for _ in range(50):
            _, _, page = _request(base, "GET", step)
            if "12 de 41" in page:
                break
        # The count in words appears exactly once in the whole
        # document; the bar still carries the proportion itself.
        assert page.count("12 de 41 obras prontas") == 1
        assert '<progress value="12" max="41"></progress>' in page
    finally:
        release.set()
        server.shutdown()
        server.server_close()


def test_reading_page_says_each_progress_sentence_once(tmp_path):
    node = Node(path=tmp_path / "shelf", name="f2-reading")
    identity = Identity.generate()
    record = node.add_work(SOURCE_BOOK, identity,
                           title="Livro Capítulos", author="Ana Autora",
                           format="epub", license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, work = _request(base, "GET", f"/work/{record.work_id}")
        status, _, _ = _request(
            base, "POST", f"/progress/{record.work_id}",
            {"token": _token(work), "status": "reading",
             "percent": "80", "note": "capítulo de teste"})
        assert status in (200, 303)
        _, _, page = _request(base, "GET",
                              f"/read/{record.work_id}?open=1")
        # The strip at the top states the saved progress; the
        # progress form at the end no longer repeats the line.
        assert page.count("Seu progresso:") == 1
        assert page.count(
            "Guardado só nesta máquina; nunca sincronizado.") == 1
        # Both chapter forms still exist and work, but the long
        # explanation (with its own "kept only on this machine")
        # is printed once, by the top form.
        assert page.count('class="chapter-mark"') == 2
        assert page.count("A porcentagem é calculada do próprio "
                          "livro") == 1
        # The work page has no strip: its form keeps the line.
        _, _, work = _request(base, "GET", f"/work/{record.work_id}")
        assert work.count("Seu progresso:") == 1
    finally:
        server.shutdown()
        server.server_close()
