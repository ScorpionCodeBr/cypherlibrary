"""A damaged reading-progress file is announced, never started over.

Hidden clients, 2026-12-18 16:32: ``reading.json`` truncated in
half opened with no notice at all -- every book healthy, zero
progress, as if the reader had never read -- and the next save
overwrote the complete records the present half still held, notes
and chapters included. Now the damaged original is kept aside
untouched under a dated name before anything is written, the
complete records before the damage come back only through the
same validation a healthy file passes, the unread rest is said
to be unknown, and the window carries the notice in Portuguese.
"""

import json
import os
import time

import pytest

from cypherlibrary import Identity, Node, ReadingState
from cypherlibrary.doctor import audit_shelf, format_report
from cypherlibrary.reading import MAX_QUARANTINES, QUARANTINE_PREFIX
from cypherlibrary.reader import Reader

WORKS = {letter: "cl1-" + letter * 64 for letter in "abcdef"}


def _shelf_state(tmp_path):
    state = ReadingState(tmp_path)
    state.set(WORKS["a"], "reading", 56, "a nota dela",
              place="titulo-75", place_label="LXXV")
    state.set(WORKS["b"], "finished", 100, "terminei chorando")
    state.set(WORKS["c"], "reading", 81, "capítulo VI")
    state.set(WORKS["d"], "want", 0)
    return (tmp_path / "reading.json").read_bytes()


def _cut_inside(raw, letter):
    """The file as a power cut left it: cut inside one record."""
    at = raw.index(f'"work_id": "{WORKS[letter]}"'.encode())
    return raw[:at + 30]


def test_truncated_quarantines_recovers_and_never_overwrites(tmp_path):
    damaged = _cut_inside(_shelf_state(tmp_path), "c")
    (tmp_path / "reading.json").write_bytes(damaged)

    state = ReadingState(tmp_path)
    recovery = state.recovery
    assert recovery is not None and recovery.unread
    assert (recovery.recovered, recovery.refused) == (2, 0)
    assert recovery.quarantine.startswith(QUARANTINE_PREFIX)
    assert recovery.persisted and not recovery.blocked
    # The original, byte for byte; the records before the cut,
    # chapter and notes included; nothing after it invented.
    kept = tmp_path / recovery.quarantine
    assert kept.read_bytes() == damaged
    first = state.get(WORKS["a"])
    assert (first.percent, first.note, first.place) == \
        (56, "a nota dela", "titulo-75")
    assert state.get(WORKS["b"]).status == "finished"
    assert state.get(WORKS["c"]) is None
    assert state.get(WORKS["d"]) is None

    # Closing without touching a book loses nothing a second
    # time, and the reader's next save never lands on the kept
    # original -- the measured failure, reversed.
    assert ReadingState(tmp_path).get(WORKS["a"]).percent == 56
    state.set(WORKS["e"], "reading", 33, "novo")
    assert kept.read_bytes() == damaged
    reopened = ReadingState(tmp_path)
    assert reopened.recovery is None  # healthy again: silence
    assert sorted(e.percent for e in reopened.entries.values()) == \
        [33, 56, 100]
    assert kept.read_bytes() == damaged


def test_window_says_it_in_portuguese_books_untouched(
        tmp_path, monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    node = Node(name="shelf", path=tmp_path)
    record = node.add_work(
        "Capítulo um.\n".encode("utf-8"), Identity.generate(),
        title="Biblioteca Livre", author="Autora", format="txt")
    state = ReadingState(tmp_path)
    state.set(record.work_id, "reading", 40, "parei aqui")
    state.set(WORKS["b"], "reading", 81)
    state.set(WORKS["c"], "reading", 10)
    raw = (tmp_path / "reading.json").read_bytes()
    (tmp_path / "reading.json").write_bytes(_cut_inside(raw, "c"))

    reader = Reader(Node(name="shelf", path=tmp_path))
    for page in (reader.home().decode(),
                 reader.vitrine_page().decode()):
        assert "O arquivo do seu progresso de leitura não pôde " \
               "ser lido inteiro." in page
        assert "Os seus livros estão intactos" in page
        assert "2 lugares salvos voltaram inteiros e conferidos." \
            in page
        assert "o LIV não tem como saber quantos lugares salvos " \
               "havia nele" in page
        assert reader.reading.recovery.quarantine in page
        assert "salvar progresso novo nunca sobrescreve ele" in page
        assert "could not be read whole" not in page
        assert "Biblioteca Livre" in page  # the book, still there
    # The recovered place is really the shelf's, not only a notice.
    assert reader.reading.get(record.work_id).percent == 40


def test_healthy_and_absent_are_untouched_and_silent(tmp_path):
    assert ReadingState(tmp_path).recovery is None
    assert list(tmp_path.iterdir()) == []  # absence writes nothing
    raw = _shelf_state(tmp_path)
    state = ReadingState(tmp_path)
    assert state.recovery is None and len(state.entries) == 4
    assert (tmp_path / "reading.json").read_bytes() == raw
    assert [p.name for p in tmp_path.iterdir()] == ["reading.json"]
    # A healthy list holding hostile records keeps the old
    # containment: entries fall alone, no quarantine, no notice.
    now = int(time.time())
    (tmp_path / "reading.json").write_text(json.dumps([
        {"work_id": WORKS["a"], "status": "reading", "percent": 10,
         "note": "", "updated": now},
        {"work_id": WORKS["b"], "status": "reading",
         "percent": 9999, "note": "", "updated": now},
        "junk",
    ]), encoding="utf-8")
    state = ReadingState(tmp_path)
    assert state.recovery is None
    assert list(state.entries) == [WORKS["a"]]


def test_complete_records_that_do_not_check_out_are_not_invented(
        tmp_path):
    now = int(time.time())

    def record(letter, **over):
        base = {"work_id": WORKS[letter], "status": "reading",
                "percent": 40, "note": "", "updated": now}
        base.update(over)
        return base

    text = "[" + ",".join(json.dumps(item) for item in (
        record("a"),
        record("b", percent=9999),
        record("c", updated=now + 10**9),
        record("d", synced=True),
    )) + ',{"work_id": "cl1-eee'  # and then the cut
    (tmp_path / "reading.json").write_text(text, encoding="utf-8")
    state = ReadingState(tmp_path)
    assert list(state.entries) == [WORKS["a"]]
    assert (state.recovery.recovered, state.recovery.refused) == (1, 3)
    assert state.recovery.unread


def test_damage_after_the_list_and_a_character_cut_in_half(tmp_path):
    raw = _shelf_state(tmp_path)
    (tmp_path / "reading.json").write_bytes(raw + b"\x00\x00lixo")
    state = ReadingState(tmp_path)
    assert len(state.entries) == 4 and state.recovery.unread

    # The cut lands inside a multi-byte character: the records
    # before it still come back, the prefix is not condemned.
    shelf = tmp_path / "outra"
    shelf.mkdir()
    raw = _shelf_state(shelf)
    at = raw.index("capítulo".encode("utf-8")) + len("capí".encode()) - 1
    (shelf / "reading.json").write_bytes(raw[:at])
    state = ReadingState(shelf)
    assert sorted(e.percent for e in state.entries.values()) == [56, 100]
    assert state.recovery.unread


def test_not_a_list_empty_and_oversized_are_kept_not_overwritten(
        tmp_path):
    for name, payload in (("dict", b'{"progresso": 1}'),
                          ("empty", b""),
                          ("junk", b"{not json")):
        shelf = tmp_path / name
        shelf.mkdir()
        (shelf / "reading.json").write_bytes(payload)
        state = ReadingState(shelf)
        assert state.entries == {} and state.recovery is not None
        assert state.recovery.recovered == 0
        kept = shelf / state.recovery.quarantine
        assert kept.read_bytes() == payload
        state.set(WORKS["a"], "reading", 5)
        assert kept.read_bytes() == payload


def test_symlink_moves_as_itself_and_is_never_followed(tmp_path):
    outside = tmp_path / "outside.json"
    outside.write_text('[{"work_id": "%s", "status": "reading", '
                       '"percent": 40}]' % WORKS["a"],
                       encoding="utf-8")
    shelf = tmp_path / "shelf"
    shelf.mkdir()
    os.symlink(outside, shelf / "reading.json")
    state = ReadingState(shelf)
    assert state.entries == {} and state.recovery is not None
    kept = shelf / state.recovery.quarantine
    assert kept.is_symlink()  # the link itself, not its target
    state.set(WORKS["b"], "reading", 7)
    assert not (shelf / "reading.json").is_symlink()
    assert "40" in outside.read_text(encoding="utf-8")  # untouched
    if hasattr(os, "mkfifo"):
        fifo = tmp_path / "fifo"
        fifo.mkdir()
        os.mkfifo(fifo / "reading.json")
        state = ReadingState(fifo)  # never hangs
        assert state.entries == {} and state.recovery.quarantine


def test_at_the_cap_nothing_is_deleted_and_saving_refuses(tmp_path):
    for n in range(MAX_QUARANTINES):
        (tmp_path / f"{QUARANTINE_PREFIX}2026010{n}-000000") \
            .write_bytes(b"antigo %d" % n)
    damaged = _cut_inside(_shelf_state(tmp_path), "c")
    (tmp_path / "reading.json").write_bytes(damaged)

    state = ReadingState(tmp_path)
    assert state.recovery.blocked == "cap"
    assert state.recovery.kept == MAX_QUARANTINES
    assert len(state.entries) == 2  # shown, never claimed saved
    assert not state.recovery.persisted
    assert (tmp_path / "reading.json").read_bytes() == damaged
    with pytest.raises(OSError):
        state.set(WORKS["e"], "reading", 33)
    assert (tmp_path / "reading.json").read_bytes() == damaged
    assert all((tmp_path / f"{QUARANTINE_PREFIX}2026010{n}-000000")
               .read_bytes() == b"antigo %d" % n
               for n in range(MAX_QUARANTINES))
    # Moved by hand, as the notice says: saving is free again.
    (tmp_path / "reading.json").rename(tmp_path / "guardado.json")
    state.set(WORKS["e"], "reading", 33)
    assert ReadingState(tmp_path).get(WORKS["e"]).percent == 33


def test_hostile_damage_stays_bounded(tmp_path):
    # Deep nesting, an unclosed giant string, a comma flood: the
    # salvage walks forward once and stops at the first bytes
    # that do not decode, so none of these can hang the opening.
    for name, payload in (
            ("deep", ("[" * 50_000 + "]" * 50_000).encode()),
            ("string", b'["' + b"a" * 5_000_000),
            ("commas", b"[" + b"," * 5_000_000),
            ("records", b"[" + b"0," * 500_000)):
        shelf = tmp_path / name
        shelf.mkdir()
        (shelf / "reading.json").write_bytes(payload)
        state = ReadingState(shelf)
        assert state.entries == {} and state.recovery is not None
        assert (shelf / state.recovery.quarantine) \
            .read_bytes() == payload


def test_doctor_never_says_delete_the_progress(tmp_path):
    node = Node(name="shelf", path=tmp_path)
    node.add_work(b"livro sintetico\n" * 50, Identity.generate(),
                  title="Livro 1632")
    (tmp_path / "reading.json").write_bytes(b'[{"work_id": "cl1-')
    report = format_report(audit_shelf(tmp_path))
    assert "não apague o arquivo" in report
    assert "reading.json.damaged-" in report
    assert "deleting it is safe" not in report
    # Read-only still: doctor moved and wrote nothing.
    assert (tmp_path / "reading.json").read_bytes() == \
        b'[{"work_id": "cl1-'
