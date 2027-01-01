"""Hidden clients on 0.42.31: the click itself starts the stocking.

Reproduced against the published 0.42.31 (hurried client, F1
ALTA + F2 MEDIA): two POSTs to /starter-works with the same
token -- the classic double click -- both answered the waiting
page, yet minutes later the shelf still held 0 works. The work
only started when the waiting page's meta refresh claimed the
consented step, so a second answer replacing the first page, a
tab closed in that breath, or a refresh that never ran silently
undid the click: no error anywhere, the button simply offered
itself again as if nothing had been asked.

Now the token-guarded POST claims its own step in the same
breath: the click is the start, and the waiting page is only a
window on work already running. These tests never follow the
refresh at all -- the shelf must stock anyway, exactly once.
"""

import http.client
import re
import time
import urllib.parse

import pytest

from cypherlibrary import Node, serve_reader_in_thread


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _request(base, method, path, fields=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=120)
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
    return re.search(r'name="token" value="([^"]+)"', page).group(1)


def _wait_stocked(node, deadline=120):
    end = time.monotonic() + deadline
    while time.monotonic() < end:
        if len(node.records) >= 49:
            return True
        time.sleep(0.2)
    return False


def test_double_click_stocks_without_any_refresh(tmp_path):
    node = Node(path=tmp_path / "shelf", name="clicks-04231")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        token = _token(home)
        first = _request(base, "POST", "/starter-works",
                         {"token": token})
        second = _request(base, "POST", "/starter-works",
                          {"token": token})
        assert first[0] == 200 and second[0] == 200
        # Neither waiting page is ever followed: no refresh, no
        # "Continue now", no claim by hand. The clicks themselves
        # must have started the one stocking.
        assert _wait_stocked(node), "double click stocked nothing"
        assert len(node.records) == 49
        assert len(node.manifests) == 49
    finally:
        server.shutdown()
        server.server_close()


def test_single_click_stocks_without_any_refresh(tmp_path):
    node = Node(path=tmp_path / "shelf", name="click-04231")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        status, _, _ = _request(base, "POST", "/starter-works",
                                {"token": _token(home)})
        assert status == 200
        assert _wait_stocked(node), "single click stocked nothing"
    finally:
        server.shutdown()
        server.server_close()
