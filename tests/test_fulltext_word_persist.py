"""Persisted word indexes (full-text index format /6).

The first full-text search of a session used to re-tokenize the
whole shelf even with the text index warm (measured 3.5s CPU on
the 48-work starter). The word index a search builds is now
persisted beside the text, under the same MAC, so the next
session loads it. These tests pin: round-trip equality with the
builder, tamper refusal, /5 migration, caps on a hand-made blob,
and node-level equivalence across a reopen.
"""

import json

from cypherlibrary import fulltext
from cypherlibrary.catalog import Identity
from cypherlibrary.fulltext import (
    INDEX_FILENAME,
    FullTextIndex,
    build_word_index,
)
from cypherlibrary.node import Node


def wid(n: int) -> str:
    return "cl1-" + "0" * 63 + str(n)


SEGMENTS = [("I", "A casa da casa grande. Capitu olhou a casa."),
            ("II", "Olhos de ressaca, olhos de cigana oblíqua.")]


def _key(tmp_path) -> bytes:
    return bytes.fromhex(
        (tmp_path / "fulltext_index.key").read_text().strip())


def test_word_index_round_trips_through_disk(tmp_path):
    index = FullTextIndex(tmp_path)
    assert index.put(wid(1), "txt", SEGMENTS)
    built = build_word_index(SEGMENTS)
    assert built is not None
    assert index.put_word_index(wid(1), "txt", built)
    index.save_if_dirty()
    reopened = FullTextIndex(tmp_path)
    assert reopened.has_word_index(wid(1), "txt")
    assert reopened.get_word_index(wid(1), "txt") == built
    # And it answers lookups exactly as the builder's index does.
    from cypherlibrary.fulltext import word_index_lookup
    assert word_index_lookup(
        reopened.get_word_index(wid(1), "txt"), {"casa"}) == \
        word_index_lookup(built, {"casa"})


def test_tampered_word_blob_is_refused_and_entry_survives(tmp_path):
    index = FullTextIndex(tmp_path)
    assert index.put(wid(1), "txt", SEGMENTS)
    assert index.put_word_index(wid(1), "txt",
                                build_word_index(SEGMENTS))
    index.save_if_dirty()
    data = json.loads((tmp_path / INDEX_FILENAME).read_text())
    words = data["entries"][0]["words"]
    data["entries"][0]["words"] = ("A" if words[0] != "A" else "B") \
        + words[1:]
    (tmp_path / INDEX_FILENAME).write_text(json.dumps(data))
    reopened = FullTextIndex(tmp_path)
    # The MAC covers the word blob: the whole entry is refused,
    # never a trusted invented index.
    assert reopened.get(wid(1), "txt") is None
    assert not reopened.has_word_index(wid(1), "txt")


def test_word_blob_from_another_work_verifies_nowhere(tmp_path):
    index = FullTextIndex(tmp_path)
    assert index.put(wid(1), "txt", SEGMENTS)
    assert index.put(wid(2), "txt", [("", "outro livro qualquer")])
    assert index.put_word_index(wid(1), "txt",
                                build_word_index(SEGMENTS))
    index.save_if_dirty()
    data = json.loads((tmp_path / INDEX_FILENAME).read_text())
    by_id = {e["work_id"]: e for e in data["entries"]}
    # Replay work 1's authenticated pair under work 2's identity.
    by_id[wid(2)]["blob"] = by_id[wid(1)]["blob"]
    by_id[wid(2)]["chars"] = by_id[wid(1)]["chars"]
    by_id[wid(2)]["words"] = by_id[wid(1)]["words"]
    by_id[wid(2)]["mac"] = by_id[wid(1)]["mac"]
    (tmp_path / INDEX_FILENAME).write_text(json.dumps(data))
    reopened = FullTextIndex(tmp_path)
    assert reopened.get(wid(2), "txt") is None
    assert reopened.get(wid(1), "txt") == SEGMENTS


def test_v5_file_migrates_and_gains_words_on_next_build(tmp_path):
    index = FullTextIndex(tmp_path)
    assert index.put(wid(1), "txt", SEGMENTS)  # mints the key
    index.save_if_dirty()
    key = _key(tmp_path)
    blob = fulltext._pack_segments(SEGMENTS)
    chars = sum(len(t) for _w, t in SEGMENTS)
    v5 = {"format": "cypherlibrary-fulltext-index/5", "entries": [
        {"work_id": wid(1), "format": "txt", "chars": chars,
         "blob": blob, "in_part": False,
         "mac": fulltext._blob_mac_v5(key, wid(1), "txt", chars,
                                      blob, False)}]}
    (tmp_path / INDEX_FILENAME).write_text(json.dumps(v5))
    migrated = FullTextIndex(tmp_path)
    assert migrated.get(wid(1), "txt") == SEGMENTS
    assert not migrated.has_word_index(wid(1), "txt")
    assert migrated.put_word_index(wid(1), "txt",
                                   build_word_index(SEGMENTS))
    migrated.save_if_dirty()
    saved = json.loads((tmp_path / INDEX_FILENAME).read_text())
    assert saved["format"] == fulltext.INDEX_FORMAT
    assert FullTextIndex(tmp_path).get_word_index(
        wid(1), "txt") == build_word_index(SEGMENTS)


def test_oversized_word_index_is_not_persisted(tmp_path):
    index = FullTextIndex(tmp_path)
    assert index.put(wid(1), "txt", SEGMENTS)
    huge = {f"token{i}": (1, (f"token{i}",)) for i in range(120_001)}
    assert not index.put_word_index(wid(1), "txt", huge)
    assert not index.has_word_index(wid(1), "txt")


def test_node_second_session_answers_from_persisted_words(tmp_path):
    curator = Identity.generate()
    node = Node(name="wp", path=tmp_path)
    node.add_work(
        "A casa grande de Capitu. Olhos de ressaca.".encode(),
        curator, title="Livro", author="Autora Exemplo",
        language="pt", license="Public domain", format="txt")
    first = node.search_full_text("Capitu")
    assert first.hits
    # The search persisted a word index for the held work.
    assert any(node.fulltext_index.has_word_index(w, "txt")
               for w in node.manifests)
    reopened = Node(name="wp", path=tmp_path)
    assert reopened.full_text_unprepared() == (0, 0)
    second = reopened.search_full_text("Capitu")
    assert [(h.record.work_id, h.occurrences) for h in second.hits] \
        == [(h.record.work_id, h.occurrences) for h in first.hits]
    # The session index came from disk, not a rebuild: it is the
    # very object the persistent index decoded.
    key = next(iter(reopened._word_indexes))
    assert reopened._word_indexes[key] is \
        reopened.fulltext_index.get_word_index(*key)
