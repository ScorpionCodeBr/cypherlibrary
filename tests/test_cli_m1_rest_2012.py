"""The rest of the M1 terminal lot (hidden clients, 2026-12-24,
on 0.40.8; fixed in this cycle).

M1 made the terminal speak Portuguese first, with the English
kept after it under a "Detalhe técnico" label. Three corners
the 0.40.8 round left behind, one per persona note:

- ``export-catalog`` answered in English only, success and
  write error alike;
- the ``get`` success carried its English line with no label,
  unlike every other bilingual answer;
- a damaged shelf's warnings on stderr (the ones ``stats``
  shows, since they ride every command) were English only.

Each now follows the house pattern: Portuguese first, then the
English under its label, nothing dropped.
"""

import json

from cypherlibrary.cli import main


def _add_book(tmp_path, capsys):
    data = str(tmp_path / "shelf")
    book = tmp_path / "book.txt"
    book.write_text("Era uma vez uma biblioteca livre.\n")
    assert main(["--data", data, "add", str(book),
                 "--title", "Meu Livro"]) == 0
    out = capsys.readouterr().out
    work_id = next(line.split()[-1] for line in out.splitlines()
                   if "work ID:" in line)
    return data, work_id


def test_export_catalog_speaks_portuguese_first(tmp_path, capsys):
    data, _ = _add_book(tmp_path, capsys)
    bundle = tmp_path / "bundle.json"
    assert main(["--data", data, "export-catalog",
                 str(bundle)]) == 0
    out = capsys.readouterr().out
    assert "Pronto: gravei o pacote do catálogo" in out
    assert out.index("Pronto: gravei") < out.index("Wrote catalog")
    assert "Detalhe técnico, em inglês" in out
    assert json.loads(bundle.read_text())["format"] == \
        "cypherlibrary-catalog-bundle/1"


def test_export_catalog_write_error_portuguese_first(tmp_path,
                                                     capsys):
    data, _ = _add_book(tmp_path, capsys)
    missing = tmp_path / "no-such-folder" / "bundle.json"
    assert main(["--data", data, "export-catalog",
                 str(missing)]) == 1
    err = capsys.readouterr().err
    assert "Não consegui gravar" in err
    assert err.index("Não consegui") < err.index("Cannot write")
    assert "Detalhe técnico, em inglês" in err


def test_get_success_labels_its_english_line(tmp_path, capsys):
    data, work_id = _add_book(tmp_path, capsys)
    dest = tmp_path / "copy.txt"
    assert main(["--data", data, "get", work_id,
                 "--out", str(dest)]) == 0
    out = capsys.readouterr().out
    assert "Pronto: gravei" in out
    label = out.index("Detalhe técnico, em inglês")
    assert out.index("Pronto: gravei") < label
    assert label < out.index("Wrote ")
    assert "verified bytes" in out


def test_damaged_trust_list_refusal_portuguese_first(tmp_path,
                                                     capsys):
    data, _ = _add_book(tmp_path, capsys)
    (tmp_path / "shelf" / "trust.json").write_text("{oops")
    assert main(["--data", data, "stats"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("A prateleira não pôde ser aberta")
    assert "Detalhe técnico, em inglês" in err
    assert "refusing to start with an unreadable trust list" in err


def test_get_unknown_labels_its_english_line(tmp_path, capsys):
    data, work_id = _add_book(tmp_path, capsys)
    dest = tmp_path / "x.txt"
    assert main(["--data", data, "get", "cl1-" + "0" * 64,
                 "--out", str(dest)]) == 1
    err = capsys.readouterr().err
    assert "Esta prateleira não guarda essa obra" in err
    assert "Detalhe técnico, em inglês" in err
    assert err.index("Detalhe técnico") < err.index("does not hold")


def test_stats_damage_warning_portuguese_first(tmp_path, capsys):
    data, _ = _add_book(tmp_path, capsys)
    records = tmp_path / "shelf" / "records.json"
    records.write_text("{ this is not json")
    assert main(["--data", data, "stats"]) == 0
    err = capsys.readouterr().err
    assert "Aviso: o arquivo de fichas" in err
    assert err.index("Aviso:") < err.index("Warning:")
    assert "Detalhe técnico, em inglês" in err
    assert "records.json is damaged" in err
