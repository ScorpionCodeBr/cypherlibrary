"""Cycle 0.40.12 regressions (hidden clients on 0.40.11).

- hurried F1: the same `add` twice minted a second identical
  signed record in silence; now it answers "already here" and
  signs nothing, while a changed field still adds a new record.
- hurried F2: `check-address` had not one Portuguese line; the
  verdict now leads in Portuguese, technical detail labelled.
- hurried F3: a port already in use answered only in English;
  it now leads in Portuguese, technical detail labelled.
- tech F1: `records.json` holding JSON null was "damaged" to
  the node loader but a legitimate empty list to the doctor;
  the doctor now names it like any other non-list.
"""

import json

from cypherlibrary.cli import main
from cypherlibrary.doctor import audit_shelf


def _add(tmp_path, book, title="Livro"):
    return main(["--data", str(tmp_path), "add", str(book),
                 "--title", title, "--author", "Ana",
                 "--license", "Public domain"])


def test_repeated_add_signs_nothing_new(tmp_path, capsys):
    book = tmp_path / "livro.txt"
    book.write_bytes(b"um livro pequeno")
    assert _add(tmp_path, book) == 0
    capsys.readouterr()
    assert _add(tmp_path, book) == 0
    out = capsys.readouterr().out
    assert "já está nesta prateleira" in out
    records = json.loads(
        (tmp_path / "records.json").read_text(encoding="utf-8"))
    assert len(records) == 1
    # A changed field is a genuinely new record and goes through.
    assert _add(tmp_path, book, title="Livro Corrigido") == 0
    records = json.loads(
        (tmp_path / "records.json").read_text(encoding="utf-8"))
    assert len(records) == 2


def test_check_address_verdict_leads_in_portuguese(tmp_path, capsys):
    assert main(["--data", str(tmp_path), "check-address",
                 "http://192.168.1.20:9", "--timeout", "0.2"]) == 1
    out = capsys.readouterr().out
    lines = [line for line in out.splitlines() if line.strip()]
    assert lines[0].startswith("Endereço conferido:")
    assert "Tipo: endereço da rede de casa" in out
    assert "Nada respondeu nesse endereço." in out
    # The technical block stays whole, under its label.
    assert "Detalhe técnico, em inglês" in out
    assert "private" in out and "nothing answered" in out


def test_port_in_use_leads_in_portuguese(tmp_path, capsys):
    from cypherlibrary import Node, serve_reader_in_thread
    server, base = serve_reader_in_thread(Node(name="busy-4012"))
    try:
        port = server.server_address[1]
        assert main(["--data", str(tmp_path), "read",
                     "--port", str(port)]) == 1
    finally:
        server.shutdown()
        server.server_close()
    err = capsys.readouterr().err
    assert "já está em uso" in err
    assert "Detalhe técnico, em inglês" in err
    assert "is already in use" in err


def test_doctor_names_records_json_null(tmp_path):
    (tmp_path / "records.json").write_text("null", encoding="utf-8")
    report = audit_shelf(tmp_path)
    messages = [f.message for f in report.findings]
    assert any("records.json should hold a JSON list" in m
               for m in messages), messages
    assert report.problems, "null records must be a problem"


def test_doctor_still_accepts_empty_list_records(tmp_path):
    (tmp_path / "records.json").write_text("[]", encoding="utf-8")
    report = audit_shelf(tmp_path)
    messages = [f.message for f in report.findings]
    assert not any("records.json should hold a JSON list" in m
                   for m in messages), messages
