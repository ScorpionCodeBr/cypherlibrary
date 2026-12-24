"""A shelf past the old 20M-character index cap.

The bundled starter alone measures 14.18M extracted characters, so
the plain /4 index (20M, arrival-order eviction) was a few novels
from re-extracting the evicted books and rewriting ~20 MB of JSON
on every search, forever. /5 keeps one compressed, authenticated
blob per work under declared character, disk, and memory caps,
decodes a work only when it is searched, evicts by real use, and
migrates a readable /4 file without re-extracting anything. These
tests hold it to equivalence first: same segments, same cuts, same
refusals.
"""

import base64
import json
import zlib

import cypherlibrary.fulltext as fulltext
import cypherlibrary.node as node_module
from cypherlibrary import Identity, Node
from cypherlibrary.fulltext import (
    INDEX_FILENAME,
    INDEX_FORMAT,
    INDEX_KEY_FILENAME,
    FullTextIndex,
)

wid = lambda n: "cl1-" + format(n, "064x")  # noqa: E731
PROSE = ("A casa junto ao rio guardava a memória da gente antiga, "
         "e o vento da noite abria a janela sobre a estrada. ")


def test_shelf_past_the_old_cap_stays_whole(tmp_path):
    index = FullTextIndex(tmp_path)
    works = {}
    for n in range(3):  # ~24M characters: past /4's whole budget
        text = (PROSE + f"Livro {n}. ") * 70_000
        works[wid(n)] = [("Capítulo um", text)]
        assert index.put(wid(n), "txt", works[wid(n)],
                         in_part=bool(n == 1)) is True
    assert index.total_chars > 20_000_000
    assert len(index) == 3 and index.evictions == 0
    index.save_if_dirty()
    # Compression, not just a bigger constant: the file is far
    # smaller than the text it holds.
    assert (tmp_path / INDEX_FILENAME).stat().st_size \
        < index.total_chars // 4
    reopened = FullTextIndex(tmp_path)
    assert len(reopened) == 3
    for n in range(3):
        segments, in_part = reopened.get_report(wid(n), "txt")
        assert segments == works[wid(n)]
        assert in_part is bool(n == 1)


def test_round_trip_is_exact_and_refusals_unchanged(tmp_path):
    index = FullTextIndex(tmp_path)
    odd = [("", ""), ("Página 2 — çãõ", "aspas \" barra \\ \x01 fim"),
           ("x" * 500, "theoria e Capitú")]
    assert index.put(wid(1), "epub", odd, in_part=True)
    assert index.put(wid(2), "txt", [])  # an empty book stays empty
    assert index.put("not-a-work", "txt", odd) is False
    assert index.put(wid(3), "exe", odd) is False
    assert index.put(wid(3), "txt",
                     [("", "a")] * 5_001) is False  # segment cap
    index.save_if_dirty()
    reopened = FullTextIndex(tmp_path)
    assert reopened.get_report(wid(1), "epub") == (odd, True)
    assert reopened.get_report(wid(2), "txt") == ([], False)
    assert reopened.get(wid(1), "pdf") is None  # wrong format
    assert reopened.holds(wid(1), "epub")
    assert not reopened.holds(wid(1), "pdf")
    # A work that leaves takes its words with it, decoded or not.
    reopened.retain({wid(2)})
    assert reopened.get(wid(1), "epub") is None
    reopened.discard(wid(2))
    assert len(reopened) == 0


def test_eviction_is_by_use_and_counted(tmp_path, monkeypatch):
    monkeypatch.setattr(fulltext, "MAX_INDEX_CHARS", 300)
    index = FullTextIndex(tmp_path)
    for n in range(3):
        assert index.put(wid(n), "txt", [("", chr(97 + n) * 100)])
    assert index.get(wid(0), "txt")  # the oldest is read again
    assert index.put(wid(3), "txt", [("", "d" * 100)])
    # The neglected work left, not the one just searched, and the
    # caller can read that a cap pushed one out.
    assert index.get(wid(1), "txt") is None
    assert index.get(wid(0), "txt") == [("", "a" * 100)]
    assert index.evictions == 1
    assert index.total_chars <= 300


def test_disk_and_memory_caps_bind(tmp_path, monkeypatch):
    monkeypatch.setattr(fulltext, "MAX_INDEX_BLOB_CHARS", 400)
    index = FullTextIndex(tmp_path)
    import random
    rng = random.Random(7)
    for n in range(6):  # text that will not compress
        text = "".join(rng.choice("abcdefghij0123456789")
                       for _ in range(300))
        index.put(wid(n), "txt", [("", text)])
    assert sum(len(e[3]) for e in index.entries.values()) <= 400
    assert index.evictions > 0
    index.save_if_dirty()
    assert (tmp_path / INDEX_FILENAME).stat().st_size < 4_000

    monkeypatch.setattr(fulltext, "MAX_INDEX_BLOB_CHARS", 48_000_000)
    monkeypatch.setattr(fulltext, "MAX_INDEX_MEMORY_CHARS", 250)
    shelf = FullTextIndex(tmp_path / "two")
    for n in range(5):
        shelf.put(wid(n), "txt", [("", PROSE * 2 + str(n))])
    shelf.save_if_dirty()
    reopened = FullTextIndex(tmp_path / "two")
    for n in range(5):  # every book answers, few stay plain
        assert reopened.get(wid(n), "txt")[0][1].endswith(str(n))
    assert sum(reopened.entries[w][2] for w in reopened._plain) <= 250


def _key(tmp_path):
    return bytes.fromhex(
        (tmp_path / INDEX_KEY_FILENAME).read_text().strip())


def test_corrupt_and_hostile_blobs_lose_only_their_entry(tmp_path):
    index = FullTextIndex(tmp_path)
    index.put(wid(1), "txt", [("", "farol real")])
    index.put(wid(2), "txt", [("", "costa real")])
    index.save_if_dirty()
    data = json.loads((tmp_path / INDEX_FILENAME).read_text())
    data["entries"][0]["blob"] = base64.b64encode(
        zlib.compress(b'[["","inventado"]]')).decode()
    (tmp_path / INDEX_FILENAME).write_text(json.dumps(data))
    reopened = FullTextIndex(tmp_path)  # MAC: edited entry refused
    assert reopened.get(wid(1), "txt") is None
    assert reopened.get(wid(2), "txt") == [("", "costa real")]

    # Even authenticated nonsense -- a decompression bomb and a
    # blob whose words are not its declared size -- decodes to a
    # dropped entry, never a crash or the machine's memory.
    key = _key(tmp_path)
    entries = []
    for n, raw, chars in (
            (3, b" " * 40_000_000, 10),
            (4, b'[["","curto"]]', 999),
            (5, b"not json", 10)):
        blob = base64.b64encode(zlib.compress(raw)).decode()
        entries.append({
            "work_id": wid(n), "format": "txt", "chars": chars,
            "blob": blob, "in_part": False, "words": None,
            "mac": fulltext._blob_mac(key, wid(n), "txt", chars,
                                      blob, False)})
    (tmp_path / INDEX_FILENAME).write_text(json.dumps(
        {"format": INDEX_FORMAT, "entries": entries}))
    reopened = FullTextIndex(tmp_path)
    for n in (3, 4, 5):
        assert reopened.get(wid(n), "txt") is None
    assert len(reopened) == 0


def test_legacy_file_migrates_without_re_extraction(tmp_path):
    index = FullTextIndex(tmp_path)
    index.put(wid(9), "txt", [("", "semente")])  # mints the key
    index.save_if_dirty()
    key = _key(tmp_path)
    segments = [("Capítulo", "palavras guardadas no formato velho")]
    legacy = {"format": "cypherlibrary-fulltext-index/4", "entries": [
        {"work_id": wid(1), "format": "epub",
         "segments": [list(s) for s in segments], "in_part": True,
         "mac": fulltext._entry_mac(key, wid(1), "epub", segments,
                                    True)},
        {"work_id": wid(2), "format": "txt",  # unauthenticated
         "segments": [["", "plantado"]], "in_part": False,
         "mac": "0" * 64},
    ]}
    (tmp_path / INDEX_FILENAME).write_text(json.dumps(legacy))
    migrated = FullTextIndex(tmp_path)
    assert migrated.get_report(wid(1), "epub") == (segments, True)
    assert migrated.get(wid(2), "txt") is None
    migrated.save_if_dirty()  # the next real save writes /5
    saved = json.loads((tmp_path / INDEX_FILENAME).read_text())
    assert saved["format"] == INDEX_FORMAT
    assert FullTextIndex(tmp_path).get(wid(1), "epub") == segments
    # An unreadable old file is an empty index, never fatal.
    (tmp_path / INDEX_FILENAME).write_text("{not json")
    assert len(FullTextIndex(tmp_path)) == 0


def test_repeat_search_extracts_and_rewrites_nothing(
        tmp_path, monkeypatch):
    node = Node(name="idx", path=tmp_path)
    curator = Identity.generate()
    for n in range(6):
        node.add_work(((PROSE + f"Livro {n}. ") * 400).encode(),
                      curator, title=f"Livro {n}",
                      author="Autora Exemplo", language="pt",
                      license="Public domain", format="txt")
    first = node.search_full_text("casa")
    assert first.total_hits == 6
    saved = (tmp_path / INDEX_FILENAME).read_bytes()

    extractions = []
    real = node_module.extract_segments_report
    monkeypatch.setattr(
        node_module, "extract_segments_report",
        lambda fmt, data: extractions.append(fmt) or real(fmt, data))
    for _ in range(2):
        again = node.search_full_text("casa")
        assert [(h.record.title, h.snippet, h.occurrences, h.kind)
                for h in again.hits] == \
            [(h.record.title, h.snippet, h.occurrences, h.kind)
             for h in first.hits]
    reopened = Node(name="idx", path=tmp_path)
    assert reopened.search_full_text("casa").total_hits == 6
    assert extractions == []  # warm and reopened alike
    assert (tmp_path / INDEX_FILENAME).read_bytes() == saved
