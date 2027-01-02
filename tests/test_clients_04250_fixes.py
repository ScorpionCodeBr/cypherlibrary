"""Hidden-client fixes for 0.42.50 -- slow-loris head cut at
15 s, the Host guard judges the port, Allow names only what the
address answers, and a seed interrupted before its first work
still states its numbers.

On 0.42.49: (MEDIA, technical) a one-byte-per-second trickle
held reader and shelf connections past the 40 s measured window
-- the total head deadline existed but was 60 s; the same client
asked for a 10-15 s cut. (BAIXA, technical, reconfirmed twice)
``Allow`` announced HEAD on addresses where HEAD itself was
refused 405, and the Host guard accepted any port. (MEDIA,
hurried F2) a seed interrupted at 1-2 s, before the first work,
printed no numbers, although the starter set's size is known.
"""

import http.client

import pytest

import cypherlibrary.cli as cli_module
import cypherlibrary.starter as starter_module
from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.cli import main as cli_main
from cypherlibrary.httpserver import REQUEST_HEAD_TOTAL_SECONDS
from cypherlibrary.reader import _host_header_is_loopback
from cypherlibrary.starter import starter_planned_count

_REAL_SEED = starter_module.seed_starter


@pytest.fixture(autouse=True)
def _restore_cli_seed_cache():
    yield
    if "seed_starter" in cli_module.__dict__:
        cli_module.seed_starter = _REAL_SEED


def test_head_total_default_is_fifteen_seconds():
    assert REQUEST_HEAD_TOTAL_SECONDS == 15


@pytest.mark.parametrize("host,port,expected", [
    ("127.0.0.1:9999", 18962, False),   # another port is not us
    ("127.0.0.1:18962", 18962, True),
    ("127.0.0.1", 18962, True),         # no port named: name only
    ("localhost:9999", 18962, False),
    ("[::1]:9999", 18962, False),
    ("[::1]:18962", 18962, True),
    ("evil.example:18962", 18962, False),
])
def test_host_guard_judges_the_port(host, port, expected):
    assert _host_header_is_loopback(host, port) is expected


def _reader_server():
    node = Node(name="allow-shelf")
    curator = Identity.generate()
    node.add_work(
        b"Capitulo um.\n", curator, title="Biblioteca Livre",
        author="Autora Exemplo", year=1911, language="pt",
        license="Public domain", format="txt",
    )
    return serve_reader_in_thread(node)


def test_wrong_port_host_gets_403_and_right_port_200():
    server, base = _reader_server()
    try:
        authority = base.split("://", 1)[1]
        served_port = int(authority.rsplit(":", 1)[1])
        for host, expected in [
            (f"127.0.0.1:{served_port + 1}", 403),
            (f"127.0.0.1:{served_port}", 200),
            ("127.0.0.1", 200),
        ]:
            conn = http.client.HTTPConnection(authority, timeout=5)
            conn.request("GET", "/", headers={"Host": host})
            response = conn.getresponse()
            response.read()
            conn.close()
            assert response.status == expected, host
    finally:
        server.shutdown()


def test_allow_names_only_what_the_address_answers():
    server, base = _reader_server()
    try:
        authority = base.split("://", 1)[1]
        conn = http.client.HTTPConnection(authority, timeout=5)
        conn.request("HEAD", "/")
        response = conn.getresponse()
        response.read()
        conn.close()
        assert response.status == 405
        assert response.getheader("Allow") == "GET, POST"
        conn = http.client.HTTPConnection(authority, timeout=5)
        conn.request("PUT", "/download/cl1-qualquer")
        response = conn.getresponse()
        response.read()
        conn.close()
        assert response.status == 405
        assert response.getheader("Allow") == "GET, HEAD"
    finally:
        server.shutdown()


def test_seed_interrupt_before_first_work_states_numbers(
        tmp_path, capsys, monkeypatch):
    data = str(tmp_path / "shelf")

    def fake_seed(node, identity, progress=None, wait_notice=None):
        raise KeyboardInterrupt

    monkeypatch.setattr(starter_module, "seed_starter", fake_seed)
    monkeypatch.setattr(cli_module, "seed_starter", fake_seed,
                        raising=False)
    assert cli_main(["--data", data, "commons", "seed"]) == 130
    err = capsys.readouterr().err
    total = starter_planned_count()
    assert total > 0
    assert f"guardadas 0 de {total}" in err
    assert f"faltam {total}" in err
