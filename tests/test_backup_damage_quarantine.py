"""The copy checks the shelf; the restore quarantines the rot.

Hidden clients 2026-12-18, two highs on the highest-stakes path a
common owner has. One flipped byte on disk rode a silent safety
copy whose manifest hashed the rotten bytes, so the copy looked
checked and healthy and months of disciplined copies could all
carry the same dead book. And one rotten chunk inside the archive
held the whole shelf hostage: 44 whole works, drafts, progress,
and the key refused for one block, which is exactly the damage an
old external drive or a tired pen drive makes.

Now creating a copy checks every chunk against the hash that is
its name (the manifest hash pass already computes it, so the
healthy path reads nothing extra) and names damaged or incomplete
works by title — in the window, before the download, with the way
onward on the same page. Restoring quarantines unverified chunk
bytes in a named folder with a plain-language note, never imports
them as a held work, never silently deletes them, and ends with a
Portuguese summary. Structural hostility — traversal, unlisted
entries, damaged or missing state and keys — still refuses the
whole archive.
"""

import http.client
import re
import zipfile
from urllib.parse import urlencode

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.backup import (
    BackupError,
    create_backup,
    restore_backup,
)
from cypherlibrary.cli import main
from cypherlibrary.display import DisplaySettings
from cypherlibrary.reader import Reader

WORKS = {
    "Livro Sadio Um": b"palavras sadias do primeiro livro\n" * 120,
    "Livro Que Estraga": b"palavras do livro que vai estragar\n" * 120,
    "Livro Sadio Dois": b"palavras sadias do terceiro livro\n" * 120,
}


def make_shelf(tmp_path, name="shelf"):
    shelf = tmp_path / name
    node = Node("shelf", path=shelf)
    identity = Identity.generate()
    records = {}
    for title, data in WORKS.items():
        records[title] = node.add_work(
            data, identity, title=title, format="txt",
            license="Public domain", chunk_size=1024)
    (shelf / "curator.key").write_text(identity.private_key_hex + "\n")
    return shelf, node, identity, records


def chunk_of(node, record):
    return node.manifests[record.work_id].chunk_ids[0]


def rewrite_archive(source, dest, transform, stored=False):
    with zipfile.ZipFile(source) as archive:
        entries = [(info.filename, archive.read(info.filename))
                   for info in archive.infolist()]
    entries = transform(entries)
    kind = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
    with zipfile.ZipFile(dest, "w", kind) as archive:
        for name, data in entries:
            archive.writestr(name, data)
    return dest


def flip_first(data):
    return bytes([data[0] ^ 0xFF]) + data[1:]


def test_a_healthy_copy_is_unchanged_and_restores_identical(tmp_path):
    shelf, node, _identity, records = make_shelf(tmp_path)
    archive = tmp_path / "shelf.zip"
    report = create_backup(shelf, archive, include_keys=True)
    assert not report.damaged
    assert report.corrupt_chunks == 0
    assert report.damaged_works == []
    restored = tmp_path / "restored"
    result = restore_backup(archive, restored)
    assert result.quarantined_total == 0
    assert (result.works_whole, result.works_total) == (3, 3)
    assert result.files == report.files
    assert result.total_bytes == report.total_bytes
    assert not (restored / "quarantine").exists()
    back = Node("restored", path=restored)
    for title, data in WORKS.items():
        assert back.get_work(records[title].work_id) == data
    for name in ("records.json", "manifests.json", "curator.key"):
        assert (restored / name).read_bytes() == \
            (shelf / name).read_bytes()


def test_one_flipped_byte_on_disk_is_named_before_the_copy_travels(
        tmp_path, capsys):
    shelf, node, _identity, records = make_shelf(tmp_path)
    rotten = chunk_of(node, records["Livro Que Estraga"])
    path = shelf / "chunks" / rotten
    path.write_bytes(flip_first(path.read_bytes()))
    report = create_backup(shelf, tmp_path / "copy.zip",
                           include_keys=True)
    # The copy is still made — the healthy works deserve it — but
    # it never pretends to be a healthy shelf.
    assert report.damaged
    assert report.corrupt_chunks == 1
    assert report.damaged_works_total == 1
    work = report.damaged_works[0]
    assert work.title == "Livro Que Estraga"
    assert work.corrupt_chunks == 1 and work.missing_chunks == 0
    assert work.total_chunks > 1
    # The terminal says the same names, in Portuguese too.
    assert main(["--data", str(shelf), "backup",
                 str(tmp_path / "copy2.zip")]) == 0
    out = capsys.readouterr().out
    assert "WARNING" in out and "já estavam danificadas" in out
    assert "Livro Que Estraga" in out
    # And restoring that copy catches the pre-existing damage by
    # the chunk's own name, even though the manifest agrees with
    # the rotten bytes.
    restored = tmp_path / "restored"
    result = restore_backup(tmp_path / "copy.zip", restored)
    assert (result.works_whole, result.works_total) == (2, 3)
    assert [item.reason for item in result.quarantined] == \
        ["not_its_name"]
    assert result.damaged_works[0].title == "Livro Que Estraga"
    assert not (restored / "chunks" / rotten).exists()
    kept = restored / "quarantine" / f"{rotten}.damaged"
    assert kept.read_bytes() == path.read_bytes()  # never deleted
    back = Node("restored", path=restored)
    assert back.get_work(records["Livro Sadio Um"].work_id) == \
        WORKS["Livro Sadio Um"]
    assert not back.has_work(records["Livro Que Estraga"].work_id)


def test_a_missing_chunk_on_disk_names_the_incomplete_work(tmp_path):
    shelf, node, _identity, records = make_shelf(tmp_path)
    gone = chunk_of(node, records["Livro Que Estraga"])
    (shelf / "chunks" / gone).unlink()
    report = create_backup(shelf, tmp_path / "copy.zip")
    assert report.damaged and report.corrupt_chunks == 0
    assert report.damaged_works[0].title == "Livro Que Estraga"
    assert report.damaged_works[0].missing_chunks == 1


def test_one_rotten_chunk_in_the_archive_no_longer_condemns_the_rest(
        tmp_path, capsys):
    shelf, node, identity, records = make_shelf(tmp_path)
    archive = tmp_path / "shelf.zip"
    create_backup(shelf, archive, include_keys=True)
    rotten = chunk_of(node, records["Livro Que Estraga"])
    hostile = rewrite_archive(
        archive, tmp_path / "rotten.zip",
        lambda entries: [
            (name, flip_first(data) if name == f"chunks/{rotten}"
             else data) for name, data in entries])
    restored = tmp_path / "restored"
    # Through the terminal the owner actually runs: the audit still
    # says the damage out loud (exit 1), and the final summary is
    # Portuguese, naming what came back and what stayed out.
    assert main(["--data", str(restored), "restore",
                 str(hostile)]) == 1
    out = capsys.readouterr().out
    assert "Restauração concluída, com o dano nomeado" in out
    assert "2 de 3 obra(s) voltaram inteiras" in out
    assert "Livro Que Estraga" in out
    assert "quarantine" in out and "nenhum foi apagado" in out
    back = Node("restored", path=restored)
    for title in ("Livro Sadio Um", "Livro Sadio Dois"):
        assert back.get_work(records[title].work_id) == WORKS[title]
    assert not back.has_work(records["Livro Que Estraga"].work_id)
    # The catalog record survives, signature untouched: the shelf
    # still knows the book exists, it just does not hold its bytes.
    assert (restored / "records.json").read_bytes() == \
        (shelf / "records.json").read_bytes()
    assert (restored / "curator.key").read_text().strip() == \
        identity.private_key_hex
    note = (restored / "quarantine" / "README.txt").read_text()
    assert "Livro Que Estraga" in note
    assert "não conferem com a cópia" in note
    assert (restored / "quarantine" / f"{rotten}.damaged").exists()
    assert not (restored / "chunks" / rotten).exists()
    # Rot is not carried forward: a later copy of the restored
    # shelf reports the quarantine folder as skipped, by name.
    again = create_backup(restored, tmp_path / "again.zip",
                          include_keys=True)
    assert any(item.path == "quarantine" for item in again.skipped)
    assert again.damaged_works[0].title == "Livro Que Estraga"


def test_a_chunk_missing_from_the_archive_is_quarantined_by_name(
        tmp_path):
    shelf, node, _identity, records = make_shelf(tmp_path)
    archive = tmp_path / "shelf.zip"
    create_backup(shelf, archive, include_keys=True)
    gone = chunk_of(node, records["Livro Que Estraga"])
    thinner = rewrite_archive(
        archive, tmp_path / "thinner.zip",
        lambda entries: [(n, d) for n, d in entries
                         if n != f"chunks/{gone}"])
    restored = tmp_path / "restored"
    result = restore_backup(thinner, restored)
    assert [(i.chunk_id, i.reason, i.kept)
            for i in result.quarantined] == [(gone, "missing", False)]
    assert (result.works_whole, result.works_total) == (2, 3)
    assert "não estava no arquivo" in \
        (restored / "quarantine" / "README.txt").read_text()


def test_a_bad_crc_stretch_is_quarantined_not_a_traceback(tmp_path):
    shelf, node, _identity, records = make_shelf(tmp_path)
    archive = tmp_path / "shelf.zip"
    create_backup(shelf, archive, include_keys=True)
    stored = rewrite_archive(archive, tmp_path / "stored.zip",
                             lambda entries: entries, stored=True)
    # Rot the stored bytes themselves, CRC left claiming the old
    # ones — the pen-drive case, not a tidy rewrite.
    raw = stored.read_bytes()
    marker = b"palavras do livro que vai estragar"
    assert marker in raw
    stored.write_bytes(raw.replace(
        marker, b"palavras do livro que vai ESTRAGAR", 1))
    restored = tmp_path / "restored"
    result = restore_backup(stored, restored)
    assert result.quarantined_total == 1
    assert result.quarantined[0].reason == "unreadable"
    assert (result.works_whole, result.works_total) == (2, 3)


def test_structural_hostility_still_refuses_the_whole_archive(tmp_path):
    shelf, _node, _identity, _records = make_shelf(tmp_path)
    archive = tmp_path / "shelf.zip"
    create_backup(shelf, archive, include_keys=True)
    cases = {
        "traversal": lambda e: e + [("../evil.txt", b"evil")],
        "unlisted": lambda e: e + [("records.json.bak", b"{}")],
        "state-tampered": lambda e: [
            (n, flip_first(d) if n == "records.json" else d)
            for n, d in e],
        "key-tampered": lambda e: [
            (n, flip_first(d) if n == "curator.key" else d)
            for n, d in e],
        "state-missing": lambda e: [
            (n, d) for n, d in e if n != "records.json"],
    }
    for label, transform in cases.items():
        hostile = rewrite_archive(
            archive, tmp_path / f"{label}.zip", transform)
        target = tmp_path / f"restored-{label}"
        with pytest.raises(BackupError):
            restore_backup(hostile, target)
        assert not target.exists(), label
        assert not list(tmp_path.glob(f"restored-{label}.restore-*"))
    assert not (tmp_path / "evil.txt").exists()


def _request(base, method, path, body=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=30)
    headers = ({"Content-Type": "application/x-www-form-urlencoded"}
               if body is not None else {})
    conn.request(method, path, body=body, headers=headers)
    response = conn.getresponse()
    data = response.read()
    out = (response.status,
           {k.lower(): v for k, v in response.getheaders()}, data)
    conn.close()
    return out


def test_the_window_warns_in_portuguese_before_handing_over_damage(
        tmp_path, monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")
    shelf, node, _identity, records = make_shelf(tmp_path)
    rotten = chunk_of(node, records["Livro Que Estraga"])
    path = shelf / "chunks" / rotten
    path.write_bytes(flip_first(path.read_bytes()))
    server, base = serve_reader_in_thread(node)
    try:
        _status, _headers, page = _request(base, "GET", "/backup")
        token = re.search(rb'name="token" value="([^"]+)"',
                          page).group(1).decode()
        status, headers, data = _request(
            base, "POST", "/backup", urlencode({"token": token}))
        # Not the file: the names first, in Portuguese, with the
        # way onward on the same page.
        assert status == 200
        assert headers["content-type"].startswith("text/html")
        assert not data.startswith(b"PK")
        text = data.decode()
        assert "já está danificada ou incompleta" in text
        assert "Livro Que Estraga" in text
        assert "1 bloco danificado" in text
        assert "Baixar a cópia mesmo assim" in text
        assert "Before you download" not in text
        status, headers, data = _request(
            base, "POST", "/backup",
            urlencode({"token": token, "confirm_damage": "1"}))
        assert status == 200
        assert headers["content-type"] == "application/zip"
        assert data.startswith(b"PK")
    finally:
        server.shutdown()
        server.server_close()


def test_the_page_names_the_real_windows_command_and_quarantine(
        tmp_path):
    _shelf, node, _identity, _records = make_shelf(tmp_path)
    settings = DisplaySettings()
    settings.language = "pt-BR"
    page = Reader(node, display=settings).backup_page().decode()
    # The installer creates no cypherlibrary command; the page now
    # says so and names the program that is actually on the machine
    # (the installer's own default folder and payload layout).
    assert "não existe um comando" in page
    assert (r"$env:LOCALAPPDATA\Programs\CypherLibrary\python"
            r"\python.exe") in page
    assert (r"$env:LOCALAPPDATA\Programs\CypherLibrary"
            r"\cypherlibrary.pyz") in page
    assert "PowerShell" in page
    assert "quarantine" in page
    assert "não condena mais o resto" in page
    # And the copy's own check is promised where the button is.
    assert "nunca finge que uma prateleira danificada" in page


def test_a_chunk_with_extra_bytes_keeps_its_manifest_sized_prefix(
        tmp_path):
    shelf, node, _identity, records = make_shelf(tmp_path)
    archive = tmp_path / "shelf.zip"
    create_backup(shelf, archive, include_keys=True)
    rotten = chunk_of(node, records["Livro Que Estraga"])
    original = (shelf / "chunks" / rotten).read_bytes()
    longer = rewrite_archive(
        archive, tmp_path / "longer.zip",
        lambda entries: [
            (name, data + b"bytes a mais que a copia nunca teve"
             if name == f"chunks/{rotten}" else data)
            for name, data in entries])
    restored = tmp_path / "restored"
    result = restore_backup(longer, restored)
    assert [(i.chunk_id, i.reason, i.kept)
            for i in result.quarantined] == \
        [(rotten, "mismatch", True)]
    # Exactly the manifest-sized prefix is preserved — not the
    # extra bytes, not a truncation to an earlier read, not nothing.
    kept = restored / "quarantine" / f"{rotten}.damaged"
    assert kept.read_bytes() == original
    assert not (restored / "chunks" / rotten).exists()
    assert (result.works_whole, result.works_total) == (2, 3)
