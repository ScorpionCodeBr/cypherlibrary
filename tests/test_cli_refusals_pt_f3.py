"""F3 (hidden clients on 0.41.0, tech + hurried): terminal
refusals that arrived in English only, and an ``add`` refusal
that named no field.

Every refusal in this battery now leads with a plain Portuguese
sentence saying what happened and that nothing was done, keeps
the original English as the labelled technical detail, and --
for catalog-field validation -- names the field and the problem
(oversized with the limit and the count, line breaks, control or
direction-override characters), so the person who typed the
fields knows what to fix. Accept/reject behaviour is unchanged:
``field_problems`` names the signer-supplied checks of
``validate`` and no others.
"""

from cypherlibrary import Identity, Node
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.cli import main


def make_record(tmp_path, **overrides):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    identity = Identity.generate()
    record = node.add_work(b"um livro pequeno\n" * 30, identity,
                           title="Livro F3")
    data = {field: getattr(record, field)
            for field in CatalogRecord.__dataclass_fields__}
    data.update(overrides)
    return CatalogRecord(**data)


def test_field_problems_names_oversized_title(tmp_path):
    record = make_record(tmp_path, title="x" * 10_000)
    problems = record.field_problems()
    assert any(p.startswith("title has 10000 characters")
               and "2000-character limit" in p for p in problems)
    assert not record.validate()


def test_field_problems_names_line_break_in_title(tmp_path):
    record = make_record(tmp_path, title="Livro\nCom\nQuebras")
    problems = record.field_problems()
    assert any(p.startswith("title carries line breaks")
               for p in problems)
    assert not record.validate()


def test_field_problems_names_control_in_author(tmp_path):
    record = make_record(tmp_path, author="Autor\x1b[31m")
    problems = record.field_problems()
    assert any(p.startswith("author carries control")
               for p in problems)
    assert not record.validate()


def test_field_problems_names_oversized_tag(tmp_path):
    record = make_record(tmp_path, tags=["y" * 500])
    problems = record.field_problems()
    assert any(p.startswith("tags[0] has 500 characters")
               for p in problems)
    assert not record.validate()


def test_field_problems_empty_for_valid_record(tmp_path):
    record = make_record(tmp_path)
    assert record.field_problems() == []
    assert record.validate()


def test_field_problems_agree_with_validate_on_signer_fields(tmp_path):
    # Equivalence over the signer-supplied fields: a mutation of
    # one of them fails validate exactly when a problem is named.
    mutations = [
        {"title": ""}, {"title": "   "}, {"title": "ok"},
        {"author": "a" * 2_001}, {"author": "Autor"},
        {"license": "l" * 2_001}, {"license": "linha1\nlinha2"},
        {"language": "p" * 201}, {"tags": ["t"] * 65},
        {"tags": [""]}, {"year": 99_999}, {"year": 1900},
    ]
    for mutation in mutations:
        record = make_record(tmp_path, **mutation)
        assert (record.field_problems() == []) == record.validate(), \
            mutation


def test_search_bad_year_filter_portuguese_first(tmp_path, capsys):
    shelf = tmp_path / "shelf"
    assert main(["--data", str(shelf), "search", "x",
                 "--year-from", "99999"]) == 2
    err = capsys.readouterr().err
    assert err.startswith("Não busquei:")
    assert "Invalid search filter: year_from must be a year " \
           "between -10000 and 10000" in err
    assert "99999" in err


def test_search_zero_limit_portuguese_first(tmp_path, capsys):
    shelf = tmp_path / "shelf"
    assert main(["--data", str(shelf), "search", "x",
                 "--limit", "0"]) == 2
    err = capsys.readouterr().err
    assert err.startswith("Não busquei:")
    assert "--limit must be positive" in err


def test_add_oversized_title_names_field_in_portuguese_first(
        tmp_path, capsys):
    shelf = tmp_path / "shelf"
    book = tmp_path / "livro.txt"
    book.write_bytes(b"outro livro\n" * 20)
    assert main(["--data", str(shelf), "add", str(book),
                 "--title", "x" * 10_000]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Não adicionei a obra:")
    assert "title has 10000 characters" in err
    assert "2000-character limit" in err


def test_add_newline_title_names_problem(tmp_path, capsys):
    shelf = tmp_path / "shelf"
    book = tmp_path / "livro.txt"
    book.write_bytes(b"outro livro\n" * 20)
    assert main(["--data", str(shelf), "add", str(book),
                 "--title", "Livro\nCom\nQuebras"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Não adicionei a obra:")
    assert "title carries line breaks or tabs" in err


def test_add_without_title_portuguese_first(tmp_path, capsys):
    shelf = tmp_path / "shelf"
    book = tmp_path / "livro.txt"
    book.write_bytes(b"outro livro\n" * 20)
    assert main(["--data", str(shelf), "add", str(book)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Não adicionei a obra:")
    assert "add needs --title" in err


def test_import_directory_deep_json_portuguese_first(tmp_path, capsys):
    shelf = tmp_path / "shelf"
    hostile = tmp_path / "dir.json"
    hostile.write_text("[" * 100_000 + "]" * 100_000,
                       encoding="utf-8")
    assert main(["--data", str(shelf), "import-directory",
                 str(hostile)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Recusei o diretório de prateleiras:")
    assert "Refused directory:" in err


def test_fetch_list_deep_json_portuguese_first(tmp_path, capsys):
    shelf = tmp_path / "shelf"
    hostile = tmp_path / "list.json"
    hostile.write_text("[" * 100_000 + "]" * 100_000,
                       encoding="utf-8")
    assert main(["--data", str(shelf), "fetch-list",
                 str(hostile)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Recusei a lista de obras:")
    assert "Refused fetch list:" in err
