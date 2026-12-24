"""Recursive-improvement cycle 2 (2026-12-17): hidden rigorous
clients found two grave network flaws and filter-UX sisters.

1. Connecting with a corrupt ``node.key`` failed, yet the shelf
   server stayed up serving the catalog while the UI said the
   network was off; retrying leaked another server, and
   disconnecting left the first one serving.
2. A public peer could redirect an automatic sync to loopback/LAN
   (urllib followed redirects unchecked), probing internal
   services even with LAN access off, and could downgrade HTTPS.
3. A hostile ``network.json`` was read whole before its size cap
   and absurd integers crashed the network page.
4. A filter error erased everything typed, folded the filters
   shut, and reported the year error in English; active filters
   had no "clear" path and an empty result blamed syncing.
"""

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.network import (
    NetworkError, NetworkService, NetworkSettings, load_settings)
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _portuguese_first(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)


def free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return max(port, 1024)


def make_service(node, port):
    return NetworkService(
        node,
        settings=NetworkSettings(
            serve_port=port, entry_points=[],
            try_port_mapping=False, sync_interval_seconds=3600),
        allow_port_mapping=False)


def test_failed_connect_never_leaves_a_server_serving(tmp_path):
    node = Node("a", path=tmp_path / "a")
    node.add_work(b"texto", Identity.generate(), title="Obra",
                  author="Autora", language="pt", format="txt",
                  license="Public domain")
    (tmp_path / "a" / "node.key").write_text("not-a-key")
    port = free_port()
    service = make_service(node, port)
    with pytest.raises(NetworkError) as caught:
        service.set_enabled(True)
    # Reader-facing, translatable, no raw internals.
    assert "fromhex" not in str(caught.value)
    assert service.running is False
    assert load_settings(tmp_path / "a").enabled is False
    # Nothing serves on the shelf port (nor the next ones a retry
    # would have leaked onto).
    for candidate in (port, port + 1):
        with pytest.raises(OSError):
            socket.create_connection(("127.0.0.1", candidate),
                                     timeout=1)
    # A second attempt fails the same clean way.
    with pytest.raises(NetworkError):
        service.set_enabled(True)
    service.set_enabled(False)
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=1)


def test_start_if_enabled_with_corrupt_key_serves_nothing(tmp_path):
    node = Node("a", path=tmp_path / "a")
    (tmp_path / "a" / "node.key").write_text("not-a-key")
    port = free_port()
    service = make_service(node, port)
    service.settings.enabled = True
    assert service.start_if_enabled() is False
    assert service.running is False
    assert "fromhex" not in service.last_error
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=1)


class _Redirector:
    def __init__(self, target):
        self.hits = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                outer.hits.append(self.path)
                self.send_response(302)
                self.send_header("Location", target + self.path)
                self.end_headers()

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever,
                         daemon=True).start()

    def close(self):
        self.httpd.shutdown()


class _Target:
    def __init__(self):
        self.hits = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                outer.hits.append(self.path)
                body = b"{}"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever,
                         daemon=True).start()

    def close(self):
        self.httpd.shutdown()


def test_sync_redirect_to_another_origin_is_never_followed():
    target = _Target()
    redirector = _Redirector(f"http://127.0.0.1:{target.port}")
    try:
        node = Node("reader")
        with pytest.raises(Exception):
            node.sync_from_url(
                f"http://127.0.0.1:{redirector.port}", timeout=3)
        # The redirect target (here loopback, in the wild a LAN
        # service named by a hostile public peer) was never hit.
        assert target.hits == []
    finally:
        redirector.close()
        target.close()


def test_hostile_settings_are_capped_and_clamped(tmp_path):
    (tmp_path / "network.json").write_text(json.dumps({
        "enabled": True,
        "last_sync_at": 10**18,
        "download_cap_bytes": 10**400,
        "downloaded_bytes": 10**400,
        "total_new_works": 10**400,
    }))
    settings = load_settings(tmp_path)
    assert settings.last_sync_at <= 4102444800  # year 2100
    assert settings.download_cap_bytes <= 10**15
    assert settings.downloaded_bytes <= 10**15
    assert settings.total_new_works <= 10**9
    # Oversized file: refused whole, network off.
    (tmp_path / "network.json").write_bytes(
        b'{"enabled": true, "pad": "' + b"x" * (300 * 1024) + b'"}')
    assert load_settings(tmp_path).enabled is False
    # Wrong format marker: not our settings, stay off.
    (tmp_path / "network.json").write_text(json.dumps(
        {"format": "something-else/9", "enabled": True}))
    assert load_settings(tmp_path).enabled is False


def _reader(tmp_path):
    node = Node("a", path=tmp_path / "a")
    node.add_work(b"texto", Identity.generate(), title="Dom Casmurro",
                  author="Machado de Assis", language="pt",
                  format="txt", license="Public domain")
    return Reader(node)


def test_filter_error_keeps_what_was_typed_and_open(tmp_path):
    reader = _reader(tmp_path)
    page = reader.search(
        "machado", error="os filtros estreitam a busca",
        raw_filters={"lang": "pt", "author": "Machado",
                     "year_from": "1900", "year_to": "1890",
                     "held": "1"},
        full_text=True).decode()
    assert '<details class="filters-wrap" open>' in page
    assert 'value="pt"' in page
    assert 'value="Machado"' in page
    assert 'value="1900"' in page and 'value="1890"' in page
    assert page.count("checked") >= 2  # full-text + held-only


def test_active_filters_offer_clear_and_empty_blames_filters(tmp_path):
    from cypherlibrary.search import SearchFilters

    reader = _reader(tmp_path)
    page = reader.search(
        "", filters=SearchFilters(languages=("fr",))).decode()
    assert "Limpar filtros" in page
    assert 'href="/search"' in page or 'href="/search?q="' in page
    assert "filtros" in page.lower()
    # The empty message must not only blame syncing.
    assert "limpe os filtros" in page.lower()


def test_disconnect_stops_serving_even_when_save_fails(tmp_path):
    """Cycle 2026-12-17 (hidden technician): disconnect saved
    settings before stopping, so a save failure (disk full,
    read-only) left the shelf serving after the user switched
    the network off. Off must mean off."""
    node = Node("a", path=tmp_path / "a")
    node.add_work(b"texto", Identity.generate(), title="Obra",
                  author="Autora", language="pt", format="txt",
                  license="Public domain")
    port = free_port()
    service = make_service(node, port)
    service.set_enabled(True)
    assert service.running is True
    settings_file = tmp_path / "a" / "network.json"
    # Saving now fails, like a full disk: the settings path
    # becomes a directory. The running service's own background
    # loop can save its settings on its own schedule, though,
    # and recreate the file in the breath between unlinking it
    # and making the directory -- under load that race failed
    # this test in full-suite chunks while it passed alone
    # (2026-12-24). Retry the swap until the directory sticks;
    # what is asserted below is unchanged.
    import time as _time
    deadline = _time.monotonic() + 30
    while True:
        settings_file.unlink(missing_ok=True)
        try:
            settings_file.mkdir()
            break
        except FileExistsError:
            if _time.monotonic() > deadline:
                raise
            _time.sleep(0.05)
    with pytest.raises(OSError):
        service.set_enabled(False)
    assert service.running is False
    assert service.settings.enabled is False
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=1)
    # The reader turns that into a plain, translated explanation
    # instead of dropping the connection.
    reader = Reader(node, data_dir=tmp_path / "a")
    reader.network = service
    with pytest.raises(NetworkError, match="no longer serving"):
        reader.network_action("disconnect", {})


def test_non_ascii_form_token_gets_403_not_a_dropped_connection(
        tmp_path):
    """compare_digest(str, str) raises TypeError on non-ASCII;
    a hostile token must be refused, not crash the handler."""
    from cypherlibrary.reader import _token_matches
    assert _token_matches("é", "abc") is False
    assert _token_matches("abc", "abc") is True
    assert _token_matches("", "abc") is False
