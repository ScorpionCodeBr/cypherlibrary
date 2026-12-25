"""A copy cut in the middle still gives back the books it can prove.

Hidden clients 2026-12-18, the commonest accident of all: half a
safety copy — an interrupted copy to an external drive — answered
"not a readable zip archive" in English, created no destination,
and restored zero of the works whose local entries were sitting
right there, each one hash-checked anyway in a whole restore. And
when a restore did quarantine one rotten block, the terminal
printed a whole English audit first ("this copy is lost", "sync
from a peer", a network that does not exist) and exited 1 with 46
of 47 works back.

Now a prefix with no central directory is salvaged under exactly
the checks a whole archive gets, in the one shared landing: the
manifest intact, no traversal or unlisted entries, each entry
decompressed no further than the manifest allotted it, a chunk in
only when it hashes to the manifest and to its own name, unverified
state and keys never in. Without the catalog, proved blocks name
no book, so that case refuses in plain Portuguese. New copies are
written in survival order — manifest, catalog, keys, state, then
each work's chunks together — because the old order (chunks in hash
order, records.json last) made half a copy hold no whole book at
all. The terminal answers in Portuguese first, with the real way
onward, and exit 3 means back but incomplete.
"""

import hashlib
import warnings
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
from cypherlibrary.cli import main


def _bytes(seed, size):
    """Incompressible-enough bytes, so a cut at half the archive is
    a cut at half the books, not inside one deflated repeat."""
    out = b""
    at = 0
    while len(out) < size:
        out += hashlib.sha256(f"{seed}-{at}".encode()).digest() * 4
        at += 1
    return out[:size]


def make_shelf(tmp_path, works=6, size=51_200):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    identity = Identity.generate()
    records = {}
    for at in range(works):
        data = _bytes(at, size)
        records[f"Livro {at}"] = (node.add_work(
            data, identity, title=f"Livro {at}", format="txt",
            license="Public domain", chunk_size=8192), data)
    (shelf / "curator.key").write_text(identity.private_key_hex + "\n")
    (shelf / "notes.json").write_text("[]\n")
    archive = tmp_path / "copy.zip"
    create_backup(shelf, archive, include_keys=True)
    return shelf, identity, records, archive


def entries_of(archive):
    with zipfile.ZipFile(archive) as whole:
        return [(info.filename, whole.read(info.filename))
                for info in whole.infolist()]


def without_central_directory(path, dest, cut=None):
    with zipfile.ZipFile(path) as whole:
        start = whole.start_dir
    data = path.read_bytes()[:start]
    dest.write_bytes(data if cut is None else data[:cut])
    return dest


def rewrite(tmp_path, name, entries, stored=False):
    path = tmp_path / name
    kind = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # duplicates
        with zipfile.ZipFile(path, "w", kind) as archive:
            for entry_name, data in entries:
                archive.writestr(entry_name, data)
    return path


def test_a_new_copy_is_written_in_survival_order(tmp_path):
    shelf, _identity, records, archive = make_shelf(tmp_path)
    with zipfile.ZipFile(archive) as whole:
        names = whole.namelist()
    # Catalog and key before any book's bytes; the old alphabetical
    # order put chunks first and records.json last.
    assert names[:4] == [MANIFEST_NAME, "records.json",
                         "manifests.json", "curator.key"]
    chunks = [name for name in names if name.startswith("chunks/")]
    assert names[-len(chunks):] == chunks
    # Each work's chunks together, in assembling order, so a prefix
    # is whole books and one cut book — hash order scattered the
    # missing half across every book (six works, zero whole).
    node = Node("shelf", path=shelf)
    expected = []
    for record, _data in records.values():
        for chunk_id in node.manifests[record.work_id].chunk_ids:
            if f"chunks/{chunk_id}" not in expected:
                expected.append(f"chunks/{chunk_id}")
    assert chunks == expected


def test_half_a_copy_gives_back_the_books_it_can_prove(tmp_path):
    shelf, identity, records, archive = make_shelf(tmp_path)
    data = archive.read_bytes()
    cut = tmp_path / "cut.zip"
    cut.write_bytes(data[:len(data) // 2])
    restored = tmp_path / "restored"
    result = restore_backup(cut, restored)
    assert result.salvaged and result.includes_keys
    assert 0 < result.works_whole < result.works_total == 6
    reasons = {item.reason for item in result.quarantined}
    assert "missing" in reasons
    assert result.lost_state_files == []
    # Catalog and key byte-exact; whole books readable whole; the
    # cut edge kept in quarantine, never imported, never deleted.
    for name in ("records.json", "manifests.json", "curator.key"):
        assert (restored / name).read_bytes() == \
            (shelf / name).read_bytes()
    back = Node("restored", path=restored)
    whole = [title for title, (record, book) in records.items()
             if back.has_work(record.work_id)
             and back.get_work(record.work_id) == book]
    assert len(whole) == result.works_whole
    note = (restored / "quarantine" / "README.txt").read_text()
    assert "Esta cópia estava cortada" in note
    assert "ficha dele no LIV" in note
    assert cut.read_bytes() == data[:len(data) // 2]  # untouched


def test_the_chunk_at_the_cut_edge_is_quarantined_as_cut(tmp_path):
    _shelf, _identity, _records, archive = make_shelf(tmp_path)
    entries = entries_of(archive)
    stored = rewrite(tmp_path, "stored.zip", entries, stored=True)
    with zipfile.ZipFile(stored) as whole:
        last_chunk = [info for info in whole.infolist()
                      if info.filename.startswith("chunks/")][-1]
        inside = last_chunk.header_offset + 30 \
            + len(last_chunk.filename) + 100
    cut = tmp_path / "cut.zip"
    cut.write_bytes(stored.read_bytes()[:inside])
    restored = tmp_path / "restored"
    result = restore_backup(cut, restored)
    cut_id = last_chunk.filename[len("chunks/"):]
    assert [(item.chunk_id, item.reason, item.kept)
            for item in result.quarantined] == \
        [(cut_id, "truncated", True)]
    assert not (restored / "chunks" / cut_id).exists()
    assert (restored / "quarantine" / f"{cut_id}.damaged").exists()
    assert "cortada no meio deste bloco" in (
        restored / "quarantine" / "README.txt").read_text()


def test_only_the_central_directory_missing_restores_whole(
        tmp_path, capsys):
    shelf, _identity, records, archive = make_shelf(tmp_path)
    prefix = without_central_directory(archive, tmp_path / "cut.zip")
    restored = tmp_path / "restored"
    # Everything proved itself, so this is a whole shelf: exit 0,
    # Portuguese first, the cut still said out loud.
    assert main(["--data", str(restored), "restore",
                 str(prefix)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("A cópia estava cortada")
    assert "6 de 6 obra(s) inteiras" in out
    back = Node("restored", path=restored)
    for record, book in records.values():
        assert back.get_work(record.work_id) == book


def test_an_intact_copy_still_restores_identical(tmp_path):
    shelf, _identity, records, archive = make_shelf(tmp_path)
    restored = tmp_path / "restored"
    result = restore_backup(archive, restored)
    assert not result.salvaged and result.lost_state_files == []
    assert (result.works_whole, result.works_total) == (6, 6)
    assert not (restored / "quarantine").exists()
    for path in shelf.rglob("*"):
        if path.is_file() and path.name not in (
                "fulltext_index.json", "fulltext_index.key",
                "render_cache.json", "render_cache.key",
                "reputation.json", "peers.json", "stocking.json",
                "network.json", "pcp-mapping.json", "relay.json"):
            twin = restored / path.relative_to(shelf)
            assert twin.read_bytes() == path.read_bytes(), path


def test_an_old_order_copy_cut_before_the_catalog_refuses_in_portuguese(
        tmp_path):
    _shelf, _identity, _records, archive = make_shelf(tmp_path)
    entries = entries_of(archive)
    # The order copies used to be written in: manifest, chunks in
    # hash order, state last. Cut before the state, the catalog is
    # genuinely gone, and blocks alone name no book.
    old = [entries[0]] \
        + sorted(e for e in entries if e[0].startswith("chunks/")) \
        + [e for e in entries[1:] if not e[0].startswith("chunks/")]
    rewritten = rewrite(tmp_path, "old.zip", old)
    with zipfile.ZipFile(rewritten) as whole:
        state_at = min(info.header_offset for info in whole.infolist()
                       if info.filename in ("records.json",
                                            "manifests.json",
                                            "collections.json"))
    cut = tmp_path / "cut.zip"
    cut.write_bytes(rewritten.read_bytes()[:state_at])
    with pytest.raises(BackupError) as refused:
        restore_backup(cut, tmp_path / "restored")
    message = str(refused.value)
    assert "catálogo" in message and "nada foi importado" in message
    assert "bloco(s) presentes" in message
    assert "logo no começo" in message  # what new copies do
    assert not (tmp_path / "restored").exists()


def test_no_intact_manifest_refuses_in_portuguese(tmp_path):
    _shelf, _identity, _records, archive = make_shelf(tmp_path)
    entries = [e for e in entries_of(archive)
               if e[0] != MANIFEST_NAME]
    headless = rewrite(tmp_path, "headless.zip", entries)
    prefix = without_central_directory(headless, tmp_path / "cut.zip")
    with pytest.raises(BackupError, match="lista de conferência"):
        restore_backup(prefix, tmp_path / "restored")
    # Cut inside the manifest itself: the same honest refusal.
    data = archive.read_bytes()
    tiny = tmp_path / "tiny.zip"
    tiny.write_bytes(data[:200])
    with pytest.raises(BackupError, match="lista de conferência"):
        restore_backup(tiny, tmp_path / "restored-2")
    assert not (tmp_path / "restored").exists()
    assert not (tmp_path / "restored-2").exists()


def test_traversal_and_unlisted_entries_refuse_the_whole_prefix(
        tmp_path):
    _shelf, _identity, _records, archive = make_shelf(tmp_path)
    entries = entries_of(archive)
    for label, extra in (("escape", ("../evil.json", b"{}")),
                         ("unlisted", ("chunks/" + "a" * 64, b"x")),
                         ("twice", entries[1])):
        hostile = rewrite(tmp_path, f"{label}.zip", entries + [extra])
        prefix = without_central_directory(
            hostile, tmp_path / f"{label}-cut.zip")
        with pytest.raises(BackupError) as refused:
            restore_backup(prefix, tmp_path / f"restored-{label}")
        assert "nada foi restaurado" in str(refused.value)
        assert not (tmp_path / f"restored-{label}").exists()
    assert not (tmp_path / "evil.json").exists()


def test_unverified_state_and_keys_never_enter_a_salvage(tmp_path):
    _shelf, _identity, records, archive = make_shelf(tmp_path)
    entries = [(name, b'{"forged": true}\n' if name == "notes.json"
                else b"00" * 32 + b"\n" if name == "curator.key"
                else data)
               for name, data in entries_of(archive)]
    rewritten = rewrite(tmp_path, "forged.zip", entries)
    prefix = without_central_directory(rewritten, tmp_path / "cut.zip")
    restored = tmp_path / "restored"
    result = restore_backup(prefix, restored)
    # The books all proved themselves and come back; the forged
    # notes and key are named as lost, imported on no trust, and
    # kept nowhere — unverified private bytes stay only in the
    # copy the person holds.
    assert (result.works_whole, result.works_total) == (6, 6)
    assert result.lost_state_files == ["curator.key", "notes.json"]
    assert not result.includes_keys
    assert not (restored / "curator.key").exists()
    assert not (restored / "notes.json").exists()
    note = (restored / "quarantine" / "README.txt").read_text()
    assert "curator.key" in note and "notes.json" in note


def test_a_zip_bomb_chunk_stops_at_the_manifest_size(tmp_path):
    _shelf, _identity, _records, archive = make_shelf(tmp_path)
    entries = entries_of(archive)
    victim = next(name for name, _ in entries
                  if name.startswith("chunks/"))
    allotted = len(dict(entries)[victim])
    # 128 MiB of zeros deflate to almost nothing; the manifest
    # allotted this chunk a few kilobytes, and that is where the
    # decompression stops — never the disk, never the memory.
    bomb = [(name, b"\0" * (128 * 1024**2) if name == victim else data)
            for name, data in entries]
    rewritten = rewrite(tmp_path, "bomb.zip", bomb)
    prefix = without_central_directory(rewritten, tmp_path / "cut.zip")
    restored = tmp_path / "restored"
    result = restore_backup(prefix, restored)
    chunk_id = victim[len("chunks/"):]
    assert [item.reason for item in result.quarantined] == ["mismatch"]
    kept = restored / "quarantine" / f"{chunk_id}.damaged"
    assert kept.stat().st_size == allotted
    assert result.works_whole == 5


def test_the_entry_cap_bounds_a_salvage(tmp_path, monkeypatch):
    _shelf, _identity, _records, archive = make_shelf(tmp_path)
    prefix = without_central_directory(archive, tmp_path / "cut.zip")
    monkeypatch.setattr(backup_module, "MAX_BACKUP_ENTRIES", 5)
    with pytest.raises(BackupError, match="trechos"):
        restore_backup(prefix, tmp_path / "restored")
    assert not (tmp_path / "restored").exists()


def test_the_terminal_speaks_portuguese_first_and_exits_three(
        tmp_path, capsys):
    _shelf, _identity, _records, archive = make_shelf(tmp_path)
    data = archive.read_bytes()
    cut = tmp_path / "cut.zip"
    cut.write_bytes(data[:len(data) // 2])
    restored = tmp_path / "restored"
    assert main(["--data", str(restored), "restore", str(cut)]) == 3
    captured = capsys.readouterr()
    out = captured.out
    assert out.startswith("A cópia estava cortada")
    assert "voltaram inteiras" in out
    assert "quarantine" in out and "nenhum foi apagado" in out
    # The real way onward, by kind of work — and no errand to a
    # volunteer network that does not exist, in either language.
    assert "pela ficha dela no LIV" in out
    assert "adicione ele de novo" in out
    assert "sync from a peer" not in out + captured.err
    assert "this copy is lost" not in out
    assert "Código de saída 3" in out
    # English exists, after, labelled for who it is for.
    assert out.index("Detalhe técnico") > out.index("Código de saída")
    assert "Restored" in out and "PROBLEM" in out


def test_a_file_that_is_not_a_zip_is_refused_in_portuguese(
        tmp_path, capsys):
    bogus = tmp_path / "foto.zip"
    bogus.write_bytes(b"\xff\xd8\xff\xe0" + b"not a copy" * 40)
    assert main(["--data", str(tmp_path / "restored"), "restore",
                 str(bogus)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Restauração recusada:")
    assert "não é uma cópia de segurança do LIV" in err
    assert "not a readable zip" not in err
    assert not (tmp_path / "restored").exists()
