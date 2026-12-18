"""Hidden clients 0.21.0, ALTA2 + a small contradiction.

Enter in a Write field used to publish: the first submit button
was Publish, with no confirmation, and a published work cannot be
edited or erased. A browser's implicit submission presses the
first submit button in tree order, so that button must be the
draft, and the form's own action must be the draft too. Publishing
stays one explicit click on its own button.

And the backup page said this machine's network settings stay
out, while peers.json (the addresses this shelf learned) rode in
the zip. New backups leave it out; restoring an older backup that
carries it still works.
"""

import json
import re
import zipfile

import pytest

from cypherlibrary.backup import create_backup, restore_backup
from cypherlibrary.display import DisplaySettings
from cypherlibrary.node import Node
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _no_language_pin(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _write_form(language="en"):
    display = DisplaySettings()
    display.language = language
    page = Reader(Node(name="empty"), display=display) \
        .write_page().decode()
    match = re.search(
        r'<form[^>]*action="(/write[^"]*)"[^>]*>(.*?)</form>',
        page, flags=re.S)
    assert match, "the Write form"
    return match.group(1), match.group(2)


def test_enter_in_a_write_field_keeps_a_draft_never_publishes():
    for language in ("en", "pt-BR"):
        action, body = _write_form(language)
        assert action == "/write/draft", action
        buttons = re.findall(r"<button[^>]*>([^<]+)</button>", body)
        assert buttons, "submit buttons"
        first = re.search(r"<button([^>]*)>", body).group(1)
        # The default button a browser presses on Enter: no
        # formaction away from the draft, and it is not Publish.
        assert 'formaction="/write"' not in first
        assert "Publish" not in buttons[0]
        assert "Publicar" not in buttons[0]
        # Publishing is still offered, explicitly.
        assert 'formaction="/write"' in body


def test_new_backup_leaves_peer_addresses_out(tmp_path):
    shelf = tmp_path / "shelf"
    shelf.mkdir()
    (shelf / "records.json").write_text("[]", encoding="utf-8")
    (shelf / "peers.json").write_text(
        json.dumps([{"address": "203.0.113.9:4000"}]),
        encoding="utf-8")
    dest = tmp_path / "copy.zip"
    report = create_backup(shelf, dest)
    with zipfile.ZipFile(dest) as archive:
        assert "peers.json" not in archive.namelist()
    assert any(item.path == "peers.json" for item in report.skipped)


def test_older_backup_carrying_peers_still_restores(tmp_path):
    # An archive made before this rule: peers.json inside, listed
    # in the manifest like any state file.
    import hashlib

    from cypherlibrary.backup import BACKUP_FORMAT, MANIFEST_NAME
    files = {"records.json": b"[]", "peers.json": b"[]"}
    manifest = {
        "format": BACKUP_FORMAT, "created_at": 1_700_000_000,
        "includes_keys": False,
        "files": [{"path": name, "size": len(data),
                   "sha256": hashlib.sha256(data).hexdigest()}
                  for name, data in sorted(files.items())],
    }
    dest = tmp_path / "old.zip"
    with zipfile.ZipFile(dest, "w") as archive:
        archive.writestr(MANIFEST_NAME, json.dumps(manifest))
        for name, data in files.items():
            archive.writestr(name, data)
    target = tmp_path / "restored"
    restore_backup(dest, target)
    assert (target / "records.json").exists()
