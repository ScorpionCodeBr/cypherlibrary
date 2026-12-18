"""One entry answers to the real size of its kind, not the total.

Speed cycle 2026-12-18 16:32, medium hostile defect: ``backup.py``
never used ``work.MAX_CHUNK_SIZE``, so the manifest's allotment was
the only per-entry bound and the only cap above it was the 256 GiB
total. Measured before the fix, in this exact shape: a truncated
copy of 263,615 bytes whose manifest allotted one chunk 256 MiB of
deflated zeros, with a wrong hash, restored the catalog and wrote
268,435,456 bytes into the quarantine (1.6s of CPU) — about a
thousandfold expansion from a file that fits in an e-mail, and the
declared total allowed far worse.

Now each entry answers to the derived size of its kind before its
bytes are touched: a chunk at most ``MAX_CHUNK_SIZE``, state at most
the shelf-wide ``MAX_STATE_FILE_BYTES``, a key at most
``MAX_KEY_FILE_BYTES``, the backup manifest under its own cap
already. An oversized chunk is quarantined by name without its
stream being opened — the books that prove themselves still come
back, and the bytes stay in the copy the person holds. Oversized
state refuses a whole archive and a salvage's catalog in plain
Portuguese, and is named as lost in a salvage, where unverified
state already went. Creating mirrors it: oversized state or key
refuses up front instead of writing an unrestorable archive, and
an oversized chunk on disk is damage even when it hashes to its
name. A chunk of exactly the real maximum, and state of exactly
its cap, still restore identical, whole and cut.
"""

import hashlib
import json
import zipfile

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary import backup as backup_module
from cypherlibrary.backup import (
    MANIFEST_NAME,
    BackupError,
    create_backup,
    restore_backup,
)
from cypherlibrary.identity import MAX_KEY_FILE_BYTES
from cypherlibrary.work import MAX_CHUNK_SIZE


def make_shelf(tmp_path, works=2):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    identity = Identity.generate()
    records = {}
    for at in range(works):
        data = (f"livro {at} ".encode() * 4000)[:30_000]
        records[at] = (node.add_work(
            data, identity, title=f"Livro {at}", format="txt",
            license="Public domain", chunk_size=8192), data)
    (shelf / "curator.key").write_text(identity.private_key_hex + "\n")
    (shelf / "notes.json").write_text("{}\n")
    archive = tmp_path / "copy.zip"
    create_backup(shelf, archive, include_keys=True)
    return shelf, identity, records, archive


def rewrite(tmp_path, name, archive, changes, *, cut=False):
    """The same copy, with ``changes`` applied to entries and the
    manifest agreeing with them (size and hash, unless a change
    says ``(data, None)`` to keep the old, now wrong, hash)."""
    with zipfile.ZipFile(archive) as whole:
        entries = [(info.filename, whole.read(info.filename))
                   for info in whole.infolist()]
    manifest = json.loads(dict(entries)[MANIFEST_NAME])
    for entry in manifest["files"]:
        if entry["path"] in changes:
            data, digest = changes[entry["path"]]
            entry["size"] = len(data)
            if digest is not None:
                entry["sha256"] = digest
    out = []
    for entry_name, data in entries:
        if entry_name == MANIFEST_NAME:
            data = (json.dumps(manifest) + "\n").encode()
        elif entry_name in changes:
            data = changes[entry_name][0]
        out.append((entry_name, data))
    path = tmp_path / name
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zipped:
        for entry_name, data in out:
            zipped.writestr(entry_name, data)
    if cut:
        with zipfile.ZipFile(path) as whole:
            start = whole.start_dir
        prefix = tmp_path / (name + ".cut")
        prefix.write_bytes(path.read_bytes()[:start])
        return prefix
    return path


def agreed(data):
    return data, hashlib.sha256(data).hexdigest()


def first_chunk(archive):
    with zipfile.ZipFile(archive) as whole:
        return next(name for name in whole.namelist()
                    if name.startswith("chunks/"))


def disk_bytes(path):
    return sum(item.stat().st_size for item in path.rglob("*")
               if item.is_file())


def test_a_truncated_chunk_bomb_writes_none_of_its_content(tmp_path):
    _shelf, _identity, records, archive = make_shelf(tmp_path)
    victim = first_chunk(archive)
    # The measured defect, at a quarter of its size so the suite
    # stays quick: 64 MiB of zeros allotted to one chunk, wrong
    # hash, no central directory. Before, the quarantine held all
    # 64 MiB; the archive itself is a few dozen kilobytes.
    bomb = rewrite(tmp_path, "bomb.zip", archive,
                   {victim: (b"\0" * (64 * 1024**2), None)}, cut=True)
    assert bomb.stat().st_size < 1024**2
    restored = tmp_path / "restored"
    result = restore_backup(bomb, restored)
    chunk_id = victim[len("chunks/"):]
    assert [(item.chunk_id, item.reason, item.kept)
            for item in result.quarantined] == \
        [(chunk_id, "oversize", False)]
    # Nothing of the content landed, anywhere: no damaged file, and
    # the whole restored shelf is smaller than one real chunk.
    assert not list((restored / "quarantine").glob("*.damaged"))
    assert disk_bytes(restored) < MAX_CHUNK_SIZE
    # The book that proved itself is whole, the damage is named in
    # Portuguese, and the copy the person holds was not touched.
    assert (result.works_whole, result.works_total) == (1, 2)
    back = Node("restored", path=restored)
    whole = [data for record, data in records.values()
             if back.has_work(record.work_id)
             and back.get_work(record.work_id) == data]
    assert len(whole) == 1
    note = (restored / "quarantine" / "README.txt").read_text()
    assert "maior do que qualquer bloco que o LIV escreve" in note
    assert "não foi descompactado nem escrito" in note


def test_a_whole_archive_chunk_bomb_is_quarantined_unwritten(tmp_path):
    _shelf, _identity, _records, archive = make_shelf(tmp_path)
    victim = first_chunk(archive)
    # Even with the manifest's hash agreeing with the zeros, a chunk
    # past the real maximum is not a chunk: size is judged before
    # the stream is opened, so agreement buys it nothing.
    bomb = rewrite(tmp_path, "bomb.zip", archive,
                   {victim: agreed(b"\0" * (MAX_CHUNK_SIZE + 1))})
    restored = tmp_path / "restored"
    result = restore_backup(bomb, restored)
    assert [(item.reason, item.kept) for item in result.quarantined] \
        == [("oversize", False)]
    assert result.works_whole == 1
    assert disk_bytes(restored) < MAX_CHUNK_SIZE


def test_a_chunk_of_exactly_the_real_maximum_restores_identical(
        tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    identity = Identity.generate()
    book = (b"capitulo " * (MAX_CHUNK_SIZE // 9 + 10))[
        :MAX_CHUNK_SIZE + 123]
    record = node.add_work(book, identity, title="Grande",
                           format="txt", license="Public domain",
                           chunk_size=MAX_CHUNK_SIZE)
    archive = tmp_path / "copy.zip"
    create_backup(shelf, archive)
    with zipfile.ZipFile(archive) as whole:
        assert max(info.file_size for info in whole.infolist()
                   if info.filename.startswith("chunks/")) \
            == MAX_CHUNK_SIZE
        start = whole.start_dir
    cut = tmp_path / "cut.zip"
    cut.write_bytes(archive.read_bytes()[:start])
    # Whole and cut: identical bytes, nothing quarantined — the cap
    # is the real maximum, not a smaller one invented here.
    for label, path in (("whole", archive), ("cut", cut)):
        restored = tmp_path / label
        result = restore_backup(path, restored)
        assert result.quarantined_total == 0
        assert (result.works_whole, result.works_total) == (1, 1)
        back = Node(label, path=restored)
        assert back.get_work(record.work_id) == book


def test_oversized_state_refuses_whole_and_is_lost_in_a_salvage(
        tmp_path, monkeypatch):
    _shelf, _identity, _records, archive = make_shelf(tmp_path)
    # The real cap is 256 MiB; shrink the module's copy of it rather
    # than write that much to cross it. This shelf's own state is
    # far below the shrunken cap, notes.json alone crosses it.
    monkeypatch.setattr(backup_module, "MAX_STATE_FILE_BYTES", 8192)
    over = agreed(b" " * 8193)
    whole = rewrite(tmp_path, "whole.zip", archive,
                    {"notes.json": over})
    with pytest.raises(BackupError) as refused:
        restore_backup(whole, tmp_path / "restored")
    message = str(refused.value)
    assert "notes.json" in message and "8193" in message
    assert "Nada foi restaurado" in message
    assert not (tmp_path / "restored").exists()
    # Cut, the same file is lost by name and the books come back.
    cut = rewrite(tmp_path, "cut.zip", archive,
                  {"notes.json": over}, cut=True)
    restored = tmp_path / "salvaged"
    result = restore_backup(cut, restored)
    assert result.lost_state_files == ["notes.json"]
    assert (result.works_whole, result.works_total) == (2, 2)
    assert not (restored / "notes.json").exists()
    assert "maiores do que um arquivo" in (
        restored / "quarantine" / "README.txt").read_text()
    # Exactly at the cap is a real file and restores byte-exact.
    exact = rewrite(tmp_path, "exact.zip", archive,
                    {"notes.json": agreed(b" " * 8192)})
    back = tmp_path / "exact"
    assert restore_backup(exact, back).works_whole == 2
    assert (back / "notes.json").read_bytes() == b" " * 8192


def test_an_oversized_catalog_refuses_a_salvage_in_portuguese(
        tmp_path, monkeypatch):
    _shelf, _identity, _records, archive = make_shelf(tmp_path)
    monkeypatch.setattr(backup_module, "MAX_STATE_FILE_BYTES", 8192)
    cut = rewrite(tmp_path, "cut.zip", archive,
                  {"records.json": agreed(b" " * 8193)}, cut=True)
    with pytest.raises(BackupError) as refused:
        restore_backup(cut, tmp_path / "restored")
    message = str(refused.value)
    assert "records.json" in message
    assert "uma cópia feita pelo LIV nunca é assim" in message
    assert not (tmp_path / "restored").exists()


def test_an_oversized_key_never_lands(tmp_path):
    _shelf, _identity, _records, archive = make_shelf(tmp_path)
    over = agreed(b"0" * (MAX_KEY_FILE_BYTES + 1))
    whole = rewrite(tmp_path, "whole.zip", archive,
                    {"curator.key": over})
    with pytest.raises(BackupError, match="curator.key"):
        restore_backup(whole, tmp_path / "restored")
    assert not (tmp_path / "restored").exists()
    cut = rewrite(tmp_path, "cut.zip", archive,
                  {"curator.key": over}, cut=True)
    restored = tmp_path / "salvaged"
    result = restore_backup(cut, restored)
    assert result.lost_state_files == ["curator.key"]
    assert not result.includes_keys
    assert result.works_whole == 2
    assert not (restored / "curator.key").exists()


def test_creating_mirrors_the_caps(tmp_path, monkeypatch):
    shelf, _identity, _records, _archive = make_shelf(tmp_path)
    # Oversized state on disk: no archive is written at all, rather
    # than one no restore would take.
    monkeypatch.setattr(backup_module, "MAX_STATE_FILE_BYTES", 8192)
    (shelf / "notes.json").write_bytes(b" " * 8193)
    with pytest.raises(BackupError, match="notes.json"):
        create_backup(shelf, tmp_path / "never.zip")
    assert not (tmp_path / "never.zip").exists()
    (shelf / "notes.json").write_text("{}\n")
    monkeypatch.undo()
    # An oversized chunk that hashes to its own name is still
    # damage — the shelf refuses to read it — named at creation,
    # and quarantined unwritten at restore while the books return.
    planted = b"\0" * (MAX_CHUNK_SIZE + 1)
    chunk_id = hashlib.sha256(planted).hexdigest()
    (shelf / "chunks" / chunk_id).write_bytes(planted)
    copy = tmp_path / "copy-2.zip"
    report = create_backup(shelf, copy, include_keys=True)
    assert report.damaged and report.corrupt_chunks == 1
    assert report.unreferenced_corrupt_chunks == 1
    restored = tmp_path / "restored"
    result = restore_backup(copy, restored)
    assert [(item.chunk_id, item.reason, item.kept)
            for item in result.quarantined] == \
        [(chunk_id, "oversize", False)]
    assert result.works_whole == 2
    assert disk_bytes(restored) < MAX_CHUNK_SIZE
