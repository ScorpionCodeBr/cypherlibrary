"""Failure messages speak Portuguese first (hidden clients on
0.42.10, tech, MÉDIA): the moment sync or a listing option failed
was exactly where a Portuguese-only reader met English only. The
house pattern leads with a plain Portuguese sentence saying what
happened and that nothing was done, then keeps the original
English as the labelled technical detail. The reader's answer to
a method it does not speak (an invented BREW) is its own page, not
the stock server's bare English one.
"""

import http.client

import pytest

from cypherlibrary import serve_reader_in_thread
from cypherlibrary.cli import main
from cypherlibrary.node import Node


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)


def test_sync_bad_address_leads_in_portuguese(tmp_path, capsys):
    code = main(["--data", str(tmp_path / "shelf"), "sync",
                 "ftp://exemplo"])
    assert code == 1
    err = capsys.readouterr().err
    first = err.splitlines()[0]
    assert first.startswith("Não é um endereço de prateleira")
    assert "Nada foi sincronizado" in err
    assert "Not a shelf address" in err
    assert "Traceback" not in err


def test_sync_dead_peer_leads_in_portuguese(tmp_path, capsys):
    code = main(["--data", str(tmp_path / "shelf"), "sync",
                 "http://127.0.0.1:9"])
    assert code == 1
    err = capsys.readouterr().err
    first = err.splitlines()[0]
    assert first.startswith("Não deu para sincronizar")
    assert "Nada foi buscado nesta rodada" in err
    assert "Sync failed" in err
    assert "Traceback" not in err


def test_negative_limit_leads_in_portuguese(tmp_path, capsys):
    code = main(["--data", str(tmp_path / "shelf"), "list",
                 "--limit", "-1"])
    assert code != 0
    err = capsys.readouterr().err
    assert "não pode ser negativa" in err
    assert "must not be negative" in err


def test_announce_bad_address_leads_in_portuguese(tmp_path, capsys):
    code = main(["--data", str(tmp_path / "shelf"), "announce",
                 "not-an-address"])
    assert code == 1
    err = capsys.readouterr().err
    assert err.splitlines()[0].startswith(
        "Não é um endereço de prateleira válido")
    assert "Not a valid peer address" in err


def test_search_expansions_lead_in_portuguese(tmp_path, capsys):
    data = str(tmp_path / "shelf")
    book = tmp_path / "licoes.txt"
    book.write_text("Lições de coisas livres.\n")
    assert main(["--data", data, "add", str(book),
                 "--title", "Lições"]) == 0
    capsys.readouterr()
    assert main(["--data", data, "search", "lições"]) == 0
    out = capsys.readouterr().out
    assert "Também procurei por:" in out
    assert "Also searched for:" in out
    assert out.index("Também procurei por:") < \
        out.index("Also searched for:")


def test_reader_unknown_method_gets_own_page(tmp_path):
    node = Node(str(tmp_path / "shelf"))
    server, base = serve_reader_in_thread(node)
    try:
        port = int(base.rsplit(":", 1)[1])
        conn = http.client.HTTPConnection("127.0.0.1", port,
                                          timeout=10)
        conn.request("BREW", "/shelf")
        response = conn.getresponse()
        body = response.read().decode("utf-8", "replace")
        assert response.status == 501
        assert "não responde desse jeito" in body
        assert "Unsupported method" not in body
        conn.close()
    finally:
        server.shutdown()
        server.server_close()
