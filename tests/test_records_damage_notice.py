"""A damaged records.json must never read as an empty shelf.

Hidden clients, 2026-12-24 (technical persona, findings F1-F3):
with records.json corrupted, list/search/stats and the reader
presented the shelf as new and empty with no warning, and an
``add`` overwrote the damaged file in silence. These tests lock
the naming and the preservation in.
"""

from cypherlibrary import Identity, Node, cli
from cypherlibrary.reader import Reader

DATA = b"A document worth keeping, copied many times over. " * 10


def _seeded_shelf(tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    node.add_work(DATA, Identity.generate(), title="Worth Keeping",
                  author="A. Writer", format="txt")
    del node
    return shelf


def _damage(shelf):
    damaged = b"{ this is not a catalog list !!!"
    (shelf / "records.json").write_bytes(damaged)
    return damaged


def test_unreadable_records_file_is_named_by_the_node(tmp_path):
    shelf = _seeded_shelf(tmp_path)
    _damage(shelf)
    node = Node("shelf", path=shelf)
    assert node.records_load_unreadable is True
    assert node.records_load_problem is not None
    assert "records.json is damaged" in node.records_load_problem
    assert node.stats()["records"] == 0
    assert "records_file_problem" in node.stats()


def test_save_never_overwrites_the_damaged_records_file(tmp_path):
    shelf = _seeded_shelf(tmp_path)
    damaged = _damage(shelf)
    node = Node("shelf", path=shelf)
    # Any save in this process (here: a direct add on the node)
    # must leave the damaged bytes untouched.
    node.add_work(b"another work", Identity.generate(),
                  title="Other", format="txt")
    assert (shelf / "records.json").read_bytes() == damaged


def test_cli_read_commands_warn_and_add_refuses(tmp_path, capsys):
    shelf = _seeded_shelf(tmp_path)
    damaged = _damage(shelf)
    assert cli.main(["--data", str(shelf), "list"]) == 0
    captured = capsys.readouterr()
    assert "Catalog is empty" in captured.out
    assert "records.json is damaged" in captured.err

    assert cli.main(["--data", str(shelf), "stats"]) == 0
    captured = capsys.readouterr()
    assert "records_file_problem" in captured.out
    assert "records.json is damaged" in captured.err

    book = tmp_path / "book.txt"
    book.write_bytes(b"a new book")
    assert cli.main(["--data", str(shelf), "add", str(book),
                     "--title", "New Book"]) == 1
    captured = capsys.readouterr()
    assert "Refused" in captured.err
    assert (shelf / "records.json").read_bytes() == damaged


def test_one_invalid_record_is_named_not_silent(tmp_path):
    shelf = _seeded_shelf(tmp_path)
    records_file = shelf / "records.json"
    import json
    entries = json.loads(records_file.read_text(encoding="utf-8"))
    entries.append({"bogus": True})
    records_file.write_text(json.dumps(entries), encoding="utf-8")
    node = Node("shelf", path=shelf)
    assert node.records_load_unreadable is False
    assert node.records_load_problem is not None
    assert "1 catalog record(s)" in node.records_load_problem


def test_reader_pages_carry_the_damage_banner(tmp_path):
    shelf = _seeded_shelf(tmp_path)
    _damage(shelf)
    node = Node("shelf", path=shelf)
    page = Reader(node).vitrine_page().decode("utf-8")
    assert "catalog file is damaged" in page
    assert "books were not deleted" in page


def test_healthy_shelf_has_no_problem(tmp_path):
    shelf = _seeded_shelf(tmp_path)
    node = Node("shelf", path=shelf)
    assert node.records_load_problem is None
    assert node.records_load_unreadable is False
    assert "records_file_problem" not in node.stats()
