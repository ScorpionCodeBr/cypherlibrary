"""0.5.0 small fixes: a backup must not silently lose comments,
likes and follows, and deleting the only trash copy for good is
a confirmed act that shows its size first."""

import json

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.backup import create_backup, restore_backup
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def test_backup_carries_notes_and_follows(tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    node.add_work(b"obra original\n" * 20, Identity.generate(),
                  title="Livro")
    (shelf / "notes.json").write_text(json.dumps(["nota"]))
    (shelf / "follows.json").write_text(json.dumps(["curador"]))
    archive = tmp_path / "shelf.zip"
    create_backup(shelf, archive)
    restored = tmp_path / "restored"
    restore_backup(archive, restored)
    assert json.loads((restored / "notes.json").read_text()) == ["nota"]
    assert json.loads(
        (restored / "follows.json").read_text()) == ["curador"]
    assert (restored / "follows.json").stat().st_mode & 0o077 == 0


def test_trash_delete_asks_first_and_shows_size(tmp_path):
    node = Node(name="trash", path=tmp_path / "shelf")
    record = node.add_work(
        ("Texto único. " * 400).encode(), Identity.generate(),
        title="Único", author="Ana", format="md", language="pt",
        kind="opinion")
    reader = Reader(node)
    reader.remove_work(record.work_id)
    assert node.in_trash(record.work_id)
    assert node.trash_size(record.work_id) > 1000
    removed = reader.removed_page().decode()
    assert "Cópia da lixeira:" in removed and "KB" in removed
    # The list only links to the confirmation; it posts no delete.
    assert f'action="/trash-delete/{record.work_id}"' not in removed
    page = reader.trash_delete_page(record.work_id).decode()
    assert "Apagar esta cópia de vez?" in page
    assert "Não tem volta" in page
    assert f'action="/trash-delete/{record.work_id}"' in page
    # Looking at the confirmation deleted nothing.
    assert node.in_trash(record.work_id)
