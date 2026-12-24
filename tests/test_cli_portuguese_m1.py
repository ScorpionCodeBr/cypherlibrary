"""M1: the terminal speaks Portuguese first (hidden-client finding).

A person sent to the terminal by the window or the site met only
English from add / get / import-catalog / repair, and import-catalog
dumped a raw Python dict. Following the doctor/restore pattern, each
of these commands now leads with a plain Portuguese summary and keeps
the English wording afterwards, labelled as technical detail — so
scripts and tests that read the English lines keep working.
"""

import json

from cypherlibrary import Identity, Node
from cypherlibrary.bundle import export_bundle
from cypherlibrary.cli import main


def make_shelf(tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    identity = Identity.generate()
    record = node.add_work(b"um livro pequeno\n" * 30, identity,
                           title="Livro M1")
    return shelf, node, identity, record


def test_add_leads_with_portuguese(tmp_path, capsys):
    shelf = tmp_path / "shelf"
    book = tmp_path / "novo.txt"
    book.write_bytes(b"outro livro\n" * 20)
    assert main(["--data", str(shelf), "add", str(book),
                 "--title", "Novo M1"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Criei uma identidade nova para esta "
                            "prateleira:")
    assert "Obra guardada nesta prateleira:" in out
    assert "continua guardada aqui mesmo quando você fechar" in out
    assert out.index("Obra guardada nesta prateleira:") \
        < out.index("Added 'Novo M1'")  # PT summary before detail


def test_add_missing_file_portuguese_first(tmp_path, capsys):
    shelf = tmp_path / "shelf"
    assert main(["--data", str(shelf), "add",
                 str(tmp_path / "nao-existe.txt"),
                 "--title", "X"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Não consegui ler o arquivo")
    assert "Cannot read" in err


def test_get_leads_with_portuguese(tmp_path, capsys):
    shelf, node, identity, record = make_shelf(tmp_path)
    out_file = tmp_path / "saiu.txt"
    assert main(["--data", str(shelf), "get", record.work_id,
                 "--out", str(out_file)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Pronto: gravei")
    assert "exatamente a obra guardada" in out


def test_get_unknown_portuguese_first(tmp_path, capsys):
    shelf, node, identity, record = make_shelf(tmp_path)
    missing = "cl1-" + "0" * 64
    assert main(["--data", str(shelf), "get", missing,
                 "--out", str(tmp_path / "x.txt")]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Esta prateleira não guarda essa obra")
    assert "does not hold" in err


def test_import_catalog_portuguese_summary_not_dict(tmp_path, capsys):
    shelf, node, identity, record = make_shelf(tmp_path)
    bundle = tmp_path / "bundle.json"
    bundle.write_bytes(export_bundle(node))
    other = tmp_path / "other"
    assert main(["--data", str(other), "import-catalog",
                 str(bundle)]) == 0
    out = capsys.readouterr().out
    first = out.splitlines()[0]
    assert first.startswith("Importação de")
    assert "entraram 1 ficha(s) de obra" in first
    assert "{'records'" not in first
    assert "Detalhe técnico, em inglês" in out


def test_import_missing_file_portuguese_first(tmp_path, capsys):
    shelf = tmp_path / "shelf"
    assert main(["--data", str(shelf), "import-catalog",
                 str(tmp_path / "nao-existe.json")]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Não consegui ler o arquivo")


def test_repair_leads_with_portuguese(tmp_path, capsys):
    shelf, node, identity, record = make_shelf(tmp_path)
    assert main(["--data", str(shelf), "repair"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Conserto da prateleira em")
    assert "nada para consertar" in out
    assert "Detalhe técnico, em inglês" in out
    assert "Repair of" in out  # technical detail still present


def test_repair_missing_shelf_portuguese_first(tmp_path, capsys):
    missing = tmp_path / "nada"
    assert main(["--data", str(missing), "repair"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Não há prateleira na pasta")
    assert "Cannot repair" in err


def test_repair_pending_remedy_is_about_pending(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    (shelf / "pending.json").write_text("LIXO {{{ nao-json",
                                        encoding="utf-8")
    from cypherlibrary.repair import repair_shelf
    report = repair_shelf(shelf)
    remedies = " ".join(i.remedy for i in report.unrepairable)
    assert "pending" in remedies
    assert "never edits manifests" not in remedies


def test_repair_json_unchanged(tmp_path, capsys):
    shelf, node, identity, record = make_shelf(tmp_path)
    assert main(["--data", str(shelf), "repair", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["unrepairable"] == 0
