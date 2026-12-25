"""M1-2: the rest of the terminal's Portuguese-first lot
(hidden clients on 0.40.10, 2026-12-24).

stats, list and search answered in English only; the refusals
of import-catalog carried their technical line with no label;
a damaged curator key refused in English only with no way out
said in Portuguese; the created-identity English line sat
unlabelled ahead of the label that covered another block; and
argparse errors/help were stock English wall to wall. Each now
follows the house pattern: Portuguese first, English kept whole
under its label, nothing dropped and no key or line renamed.
"""

import pytest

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


def test_stats_portuguese_first_keys_unchanged(tmp_path, capsys):
    data, _ = _add_book(tmp_path, capsys)
    assert main(["--data", data, "stats"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Prateleira my-shelf: 1 ficha(s)")
    assert "1 obra(s) guardada(s) aqui" in out
    label = out.index("Detalhe técnico, em inglês")
    assert label < out.index("works_held: 1")
    assert "pin_policy: pin everything offered" in out


def test_search_results_portuguese_header(tmp_path, capsys):
    data, _ = _add_book(tmp_path, capsys)
    assert main(["--data", data, "search", "Meu"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Busca no catálogo: 1 ficha(s)")
    assert "(held here)" in out
    assert "catalogued by" in out


def test_search_full_text_closing_portuguese_first(tmp_path, capsys):
    data, _ = _add_book(tmp_path, capsys)
    assert main(["--data", data, "search", "biblioteca",
                 "--full-text"]) == 0
    out = capsys.readouterr().out
    assert "Busquei dentro de 1 obra(s)" in out
    assert out.index("Busquei dentro") < out.index("Searched 1")


def test_import_catalog_refusals_labelled(tmp_path, capsys):
    data, _ = _add_book(tmp_path, capsys)
    missing = tmp_path / "nope.json"
    assert main(["--data", data, "import-catalog",
                 str(missing)]) == 1
    err = capsys.readouterr().err
    assert err.index("Não consegui ler") < err.index("Cannot read")
    assert "Detalhe técnico, em inglês" in err
    bad = tmp_path / "bad.json"
    bad.write_text("{ not json")
    assert main(["--data", data, "import-catalog",
                 str(bad)]) == 1
    err = capsys.readouterr().err
    assert err.index("Importação recusada") < err.index("Refused bundle")
    assert "Detalhe técnico, em inglês" in err


def test_import_catalog_budget_flag_portuguese_first(tmp_path, capsys):
    data, _ = _add_book(tmp_path, capsys)
    bundle = tmp_path / "b.json"
    bundle.write_text("{}")
    assert main(["--data", data, "import-catalog", str(bundle),
                 "--max-new-curators", "-2"]) == 1
    err = capsys.readouterr().err
    assert err.index("Recusado: --max-new-curators") < \
        err.index("must be 0 or more")


def test_damaged_curator_key_refusal_portuguese_first(tmp_path, capsys):
    data = str(tmp_path / "shelf")
    (tmp_path / "shelf").mkdir()
    (tmp_path / "shelf" / "curator.key").write_bytes(b"short")
    book = tmp_path / "book.txt"
    book.write_text("x\n")
    with pytest.raises(SystemExit) as caught:
        main(["--data", data, "add", str(book), "--title", "X"])
    assert caught.value.code == 1
    err = capsys.readouterr().err
    assert err.startswith("Recusado: a chave curator.key")
    assert "apague curator.key" in err
    assert err.index("Recusado") < err.index("cannot use curator.key")
    assert "Detalhe técnico, em inglês" in err
    # The damaged key was left exactly as it was.
    assert (tmp_path / "shelf" / "curator.key").read_bytes() == b"short"


def test_created_identity_english_labelled(tmp_path, capsys):
    _, _ = _add_book(tmp_path, capsys)
    # _add_book already drained the add output; rerun on a fresh
    # shelf to see the identity lines in order.
    data2 = str(tmp_path / "shelf2")
    book = tmp_path / "book2.txt"
    book.write_text("y\n")
    assert main(["--data", data2, "add", str(book),
                 "--title", "Outro"]) == 0
    out = capsys.readouterr().out
    assert out.index("Criei uma identidade nova") < \
        out.index("Detalhe técnico, em inglês")
    assert out.index("Detalhe técnico, em inglês") < \
        out.index("Created curator identity")


def test_argparse_error_portuguese_first(tmp_path, capsys):
    with pytest.raises(SystemExit) as caught:
        main(["serach"])
    assert caught.value.code == 2
    err = capsys.readouterr().err
    assert err.startswith("Esse comando não foi entendido")
    assert "Você quis dizer 'search'?" in err
    assert err.index("Você quis dizer") < err.index("Did you mean")
    assert "Detalhe técnico, em inglês" in err


def test_help_has_portuguese_frame(tmp_path, capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--help"])
    assert caught.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("Ajuda do LIV:")
    assert "usage: cypherlibrary" in out
