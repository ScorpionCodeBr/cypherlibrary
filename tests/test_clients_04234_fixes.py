"""Hidden clients on 0.42.34: the three convergent LOW findings.

(1) All three personas: after the first book landed, the home /
Showcase stopped offering the remaining starter works -- only the
Shelf did. The home now offers them too, under the same name,
while any are missing, and stops once the shelf is complete.

(2) Technical F1: the showcase download ``/showcase/book.epub``
sent no Content-Security-Policy, while the shelf's own downloads
send ``CSP: sandbox``. Both doors serve the same bytes, so both
send the same hardening.

(3) Technical F3: killing the server mid-stocking left orphaned
``.curator.key-*.tmp`` files (key material) in the shelf folder.
Opening the shelf now sweeps temporaries old enough that no real
creation can still be in flight, and never touches a fresh one.
"""

import http.client
import os
import re
import time
import urllib.parse

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary.identity import (Identity,
                                    load_or_create_identity_file)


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


def test_home_offers_starter_works_after_first_book(tmp_path):
    node = Node(path=tmp_path / "shelf", name="shelf-04234")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        assert home.count('action="/starter-works"') == 1, (
            "empty home must offer the starter works exactly once")
        status, _, _ = _request(base, "POST", "/showcase/read",
                                {"token": _token(home)})
        assert status in (200, 303)
        end = time.monotonic() + 60
        while time.monotonic() < end and not node.manifests:
            time.sleep(0.2)
        assert node.manifests, "showcase book never shelved"
        _, _, home = _request(base, "GET", "/")
        assert home.count('action="/starter-works"') == 1, (
            "home lost the starter-works offer after the first "
            "book landed, while 48 starter works are still missing")
        _, _, shelf = _request(base, "GET", "/shelf")
        assert shelf.count('action="/starter-works"') == 1
    finally:
        server.shutdown()


def test_showcase_download_sends_csp_sandbox(tmp_path):
    node = Node(path=tmp_path / "shelf", name="shelf-04234-csp")
    server, base = serve_reader_in_thread(node)
    try:
        status, headers, _ = _request(base, "GET",
                                      "/showcase/book.epub")
        assert status == 200
        assert headers.get("Content-Security-Policy") == "sandbox", (
            "showcase download must send the same CSP sandbox the "
            "shelf's downloads send")
        status, headers, _ = _request(
            base, "GET", "/showcase/book.epub")
        assert status == 200
        assert "attachment" in headers.get("Content-Disposition", "")
    finally:
        server.shutdown()


def test_stale_key_tmp_swept_fresh_one_kept(tmp_path):
    key_file = tmp_path / "curator.key"
    identity, created = load_or_create_identity_file(key_file)
    assert created
    stale = tmp_path / ".curator.key-stale123.tmp"
    stale.write_text(Identity.generate().private_key_hex + "\n")
    old = time.time() - 3600
    os.utime(stale, (old, old))
    fresh = tmp_path / ".curator.key-fresh456.tmp"
    fresh.write_text(Identity.generate().private_key_hex + "\n")
    other = tmp_path / ".node.key-stale789.tmp"
    other.write_text(Identity.generate().private_key_hex + "\n")
    os.utime(other, (old, old))
    again, created_again = load_or_create_identity_file(key_file)
    assert not created_again
    assert again.public_key_hex == identity.public_key_hex
    assert not stale.exists(), "stale key temporary was not swept"
    assert fresh.exists(), "a fresh (in-flight) temporary was touched"
    assert other.exists(), "another key's temporary was touched"
