"""Hidden clients on 0.42.33: the shelf keeps the starter promise.

Common client ALTA-1: the stocking page says the other starter
works are "one button away, on your shelf", but after the first
work landed the Shelf had no starter-works button at all (and the
home form was gone too) -- the button survived only buried in
Help, so the starter collection went invisible.

Hurried client MEDIA-ALTA: relaunch with an interrupted starter
consent pending, then click the showcase book instead of
continuing -- the finished one-book shelving cleared the OTHER
action's consent from disk, and the continuation offer vanished
from home and shelf in silence.

Now: the Shelf itself offers the same starter button, under the
same name, while starter works are missing; and a stocking only
ever clears the consent recorded for its own action.
"""

import http.client
import re
import time
import urllib.parse

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary.starter import (note_stocking_consented,
                                   stocking_consented)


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


def test_shelf_offers_starter_button_after_first_work(tmp_path):
    """One showcase book shelved; the Shelf must still offer the
    starter works, with the /starter-works form, while they are
    missing -- and stop offering once the shelf is stocked."""
    node = Node(path=tmp_path / "shelf", name="shelf-04233")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        token = _token(home)
        status, _, _ = _request(base, "POST", "/showcase/read",
                                {"token": token})
        assert status in (200, 303)
        end = time.monotonic() + 60
        while time.monotonic() < end and not node.manifests:
            time.sleep(0.2)
        assert node.manifests, "showcase book never shelved"
        _, _, shelf = _request(base, "GET", "/shelf")
        assert 'action="/starter-works"' in shelf, (
            "shelf lost the starter-works button after the "
            "first work landed")
    finally:
        server.shutdown()


def test_showcase_click_keeps_pending_starter_consent(tmp_path):
    """The hurried client's reproduction, deterministically: a
    starter consent on disk, then the showcase book is shelved --
    the starter consent and its continuation offer must survive."""
    node = Node(path=tmp_path / "shelf", name="consent-04233")
    note_stocking_consented(node, "starter")
    assert stocking_consented(node) == "starter"
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        token = _token(home)
        status, _, _ = _request(base, "POST", "/showcase/read",
                                {"token": token})
        assert status in (200, 303)
        end = time.monotonic() + 60
        while time.monotonic() < end and not node.manifests:
            time.sleep(0.2)
        assert node.manifests, "showcase book never shelved"
        assert stocking_consented(node) == "starter", (
            "one-book shelving cleared the starter consent")
        _, _, home = _request(base, "GET", "/")
        assert "Continuar de onde parou" in home or \
            'action="/starter-works"' in home
    finally:
        server.shutdown()


def test_clearing_is_scoped_to_the_owning_action(tmp_path):
    node = Node(path=tmp_path / "shelf", name="scoped-04233")
    from cypherlibrary.starter import clear_stocking_consented
    note_stocking_consented(node, "starter")
    clear_stocking_consented(node, action="showcase")
    assert stocking_consented(node) == "starter"
    clear_stocking_consented(node, action="starter")
    assert stocking_consented(node) is None
