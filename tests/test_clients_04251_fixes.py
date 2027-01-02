"""Hidden-client fixes for 0.42.51 -- a successful HEAD at a byte
door states its Allow, and Ctrl-C with the reader open ends the
way Ctrl-C during startup already did.

On 0.42.50: (BAIXA, technical) HEAD /download/<work> answered 200
with no Allow header at all, while the 405 refusal at the same
door announced "GET, HEAD" -- the answer that welcomed the probe
did not say the probe was welcome. (BAIXA, hurried) Ctrl-C with
the reader open exited 0 in silence; during startup the same key
answered 130 with a sentence.
"""

import http.client

import pytest

import cypherlibrary.cli as cli_module
import cypherlibrary.reader as reader_module
from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.cli import main as cli_main

TEXT = "Capítulo um.\nA biblioteca não tem dono.\n".encode("utf-8")


def _shelf_with_work():
    node = Node(name="allow-head-shelf")
    curator = Identity.generate()
    record = node.add_work(
        TEXT, curator, title="Biblioteca Livre",
        author="Autora Exemplo", year=1911, language="pt",
        license="Public domain", format="txt",
    )
    return node, record


def _request(base, method, path):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=5)
    conn.request(method, path)
    response = conn.getresponse()
    body = response.read()
    headers = dict(response.getheaders())
    conn.close()
    return response.status, headers, body


def test_head_download_200_states_allow_and_no_body():
    node, record = _shelf_with_work()
    server, base = serve_reader_in_thread(node)
    try:
        status, headers, body = _request(
            base, "HEAD", f"/download/{record.work_id}")
        assert status == 200
        assert headers.get("Allow") == "GET, HEAD"
        assert body == b""
        assert int(headers["Content-Length"]) == len(TEXT)
    finally:
        server.shutdown()


def test_head_download_with_range_206_states_allow():
    node, record = _shelf_with_work()
    server, base = serve_reader_in_thread(node)
    try:
        conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                          timeout=5)
        conn.request("HEAD", f"/download/{record.work_id}",
                     headers={"Range": "bytes=0-3"})
        response = conn.getresponse()
        response.read()
        assert response.status == 206
        assert response.getheader("Allow") == "GET, HEAD"
        conn.close()
    finally:
        server.shutdown()


def test_get_download_unchanged():
    # The GET answer itself is untouched by this slice.
    node, record = _shelf_with_work()
    server, base = serve_reader_in_thread(node)
    try:
        status, headers, body = _request(
            base, "GET", f"/download/{record.work_id}")
        assert status == 200
        assert body == TEXT
    finally:
        server.shutdown()


class _InterruptingServer:
    """A reader server whose serve_forever is Ctrl-C itself."""

    server_address = ("127.0.0.1", 18971)

    def serve_forever(self):
        raise KeyboardInterrupt

    def server_close(self):
        pass


def test_serve_reader_lets_ctrl_c_rise(tmp_path, monkeypatch):
    node, _record = _shelf_with_work()
    monkeypatch.setattr(
        reader_module, "make_reader_server",
        lambda node, host, port, data_dir=None: _InterruptingServer())
    with pytest.raises(KeyboardInterrupt):
        reader_module.serve_reader(
            node, host="127.0.0.1", port=18971,
            data_dir=str(tmp_path))


def test_read_ctrl_c_while_open_exits_130_with_sentence(
        tmp_path, capsys, monkeypatch):
    def interrupting_serve(node, host, port, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli_module, "serve_reader",
                        interrupting_serve)
    data = str(tmp_path / "shelf")
    assert cli_main(["--data", data, "read"]) == 130
    err = capsys.readouterr().err
    assert "Interrompido por você (Ctrl-C)" in err
