"""Cycle 2026-12-24 22:12 -03 regressions.

Three named findings from the hidden clients on 0.40.11:

- tech F2: an unreadable derived file (holdings.json) was named
  by doctor only as a warning, and repair said "nothing to
  repair" without ever mentioning the file. Repair still never
  touches derived state, but it now names it in its skipped list.
- tech F3: the terminal search accepted a query of any length
  with no declared cap. The cap is now declared (500 characters,
  the reader's own), announced in Portuguese first when it cuts.
- common F3 (honesty half): the reading-preparation page never
  said that closing LIV mid-preparation loses the preparation.
  It says so now, in both languages; the book itself is safe.
"""

from cypherlibrary import Identity, Node
from cypherlibrary.cli import MAX_CLI_QUERY_LENGTH, main as cli_main
from cypherlibrary.repair import repair_shelf


def _shelf(tmp_path):
    data_dir = str(tmp_path / "shelf")
    node = Node("shelf", path=data_dir)
    ana = Identity.generate()
    node.add_work(b"needle text", ana, title="Needle Book",
                  author="A", format="txt", language="en")
    return data_dir


def test_repair_names_unreadable_derived_file(tmp_path):
    data_dir = _shelf(tmp_path)
    holdings = tmp_path / "shelf" / "holdings.json"
    holdings.write_text("CORRUPT {{{ not json", encoding="utf-8")
    before = holdings.read_bytes()
    report = repair_shelf(data_dir)
    named = [s for s in report.skipped if s.path == "holdings.json"]
    assert named, "repair must name the unreadable derived file"
    assert "not readable JSON" in named[0].reason
    assert "no book is lost" in named[0].reason
    assert not named[0].blocking
    assert report.exit_code == 0
    # Repair never touches derived state, named or not.
    assert holdings.read_bytes() == before


def test_repair_quiet_about_healthy_derived_file(tmp_path):
    data_dir = _shelf(tmp_path)
    report = repair_shelf(data_dir)
    assert not [s for s in report.skipped
                if s.path == "holdings.json"]


def test_cli_search_declares_and_applies_query_cap(tmp_path, capsys):
    data_dir = _shelf(tmp_path)
    query = "needle " + "x" * (MAX_CLI_QUERY_LENGTH + 100)
    assert cli_main(["--data", data_dir, "search", query]) == 0
    out = capsys.readouterr().out
    assert "Consulta longa demais" in out
    assert str(MAX_CLI_QUERY_LENGTH) in out
    # The cut query still searches: its first word matches.
    assert "Needle Book" in out


def test_cli_search_under_cap_stays_quiet(tmp_path, capsys):
    data_dir = _shelf(tmp_path)
    assert cli_main(["--data", data_dir, "search", "needle"]) == 0
    out = capsys.readouterr().out
    assert "Consulta longa demais" not in out
    assert "Needle Book" in out


def test_cli_search_full_text_cap_announced(tmp_path, capsys):
    data_dir = _shelf(tmp_path)
    query = "needle " + "y" * (MAX_CLI_QUERY_LENGTH + 10)
    assert cli_main(["--data", data_dir, "search", query,
                     "--full-text"]) == 0
    out = capsys.readouterr().out
    assert "Consulta longa demais" in out


def test_preparing_page_says_closing_loses_the_preparation(
        monkeypatch):
    # Common F3: an interrupted preparation silently restarted
    # from zero. The page now says, before anyone closes
    # anything, that closing loses the preparation in progress
    # (the book itself stays safe on the shelf).
    import http.client

    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)

    from cypherlibrary import serve_reader_in_thread

    from test_app_reading_027 import SOURCE_BOOK

    node = Node(name="cycle-2212-preparing")
    record = node.add_work(
        SOURCE_BOOK, Identity.generate(), title="Meu Livro",
        author="Ana Autora", format="epub", license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        conn = http.client.HTTPConnection(
            base.split("://", 1)[1], timeout=10)
        conn.request("GET", f"/read/{record.work_id}")
        page = conn.getresponse().read().decode()
        conn.close()
        assert "está preparando este livro" in page
        assert "Se você fechar o LIV" in page
        # Since 0.42.24 the warning is one short sentence
        # (hidden clients on 0.42.23: the stacked caveats
        # scared more than they informed): closing restarts
        # the preparation, the book itself stays safe.
        assert "começa de novo na próxima vez" in page
        assert "continua guardado na sua prateleira" in page
    finally:
        server.shutdown()
        server.server_close()
