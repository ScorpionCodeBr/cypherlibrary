"""The session word index and the positions walk: same answers, faster.

Equivalence is the gate, not speed: the in-memory index must return
the scan's own counts and surface spellings -- accents, old
spelling, hyphenated printings, the surface cap, honest zeros --
and the passage walk that finds positions once must return the
slice walk's own passages, window cuts included. A work the budget
cuts, a token that is not _old_spelling's fixed point, a damaged
chunk, and a vocabulary past a declared cap all take the scan.
"""

import random

from cypherlibrary import Identity, Node
from cypherlibrary import fulltext, node as node_module
from cypherlibrary.fulltext import (
    MAX_ANCHORS_EXAMINED,
    PASSAGE_WINDOW_CHARS,
    _passages,
    _scan_tokens,
    _spans,
    _token_pattern,
    build_word_index,
    match_segments,
    parse_full_text_query,
    word_index_lookup,
)

# Old spelling in an ASCII segment (the scan's skip must agree),
# accents and combining marks in another, a word printed twice
# inside one raw word, capitals, and a phrase.
SEGMENTS = [
    ("cap 1", "A theoria do medalhao. Elle abrio a janella da "
              "casa-casa, e a sciencia do pae era a pharmacia. "
              "casa CASA anno accao"),
    ("cap 2", "Capitú tinha olhos de ressaca. CAPITÚ, Capitú, "
              "capitú! A ação do pai, a janela bela, Iaiá e Yaya. "
              "condemnados condenados"),
    ("cap 3", "olhos de ressaca outra vez, e o farol longe do mar. "
              "de a o que e do da em um para com uma os no se"),
]

QUERIES = [
    "casa", "teoria", "ele janela bela", "ação pai iaiá", "Capitú",
    "ano", "ciência", "farmácia", '"olhos de ressaca"',
    "olhos ressaca farol", "zxqwvkj", "de", "medalhão",
    "de a o que e do da em um para com uma os no se casa farol",
]


def test_word_index_answers_exactly_what_the_scan_answers():
    index = build_word_index(SEGMENTS)
    assert index is not None
    for query in QUERIES:
        wanted = set(parse_full_text_query(query).tokens)
        assert word_index_lookup(index, wanted) == \
            _scan_tokens(SEGMENTS, wanted), query
        assert match_segments(SEGMENTS, query, word_index=index) == \
            match_segments(SEGMENTS, query), query
    # The hyphenated printing is two, the capitals are the book's.
    counts, surfaces = word_index_lookup(index, {"casa", "capitu"})
    assert counts["casa"] == 4 and counts["capitu"] == 4
    assert "CAPITÚ" in surfaces["capitu"]


def test_surface_cap_keeps_the_same_256_spellings():
    # 400 spellings of one word (combining marks the fold strips),
    # then the first ones again: the cap must keep the scan's 256,
    # in first-appearance order, and the count stays exact.
    variants = ["casa" + "".join(chr(0x300 + bit)
                                 for bit in range(9) if i >> bit & 1)
                for i in range(400)]
    segments = [("", " ".join(variants)),
                ("", " ".join(variants[:10] + variants[-10:]))]
    index = build_word_index(segments)
    answered = word_index_lookup(index, {"casa"})
    assert answered == _scan_tokens(segments, {"casa"})
    assert answered[0]["casa"] == 420
    assert len(answered[1]["casa"]) == 256


def test_a_token_that_is_not_a_fixed_point_takes_the_scan():
    index = build_word_index(SEGMENTS)
    # condemnnados folds to condemnados, which folds again: the
    # scan counts the surface folding to the token itself, the
    # index files it further on, so the index must refuse.
    assert word_index_lookup(index, {"condemnados"}) is None
    assert match_segments(SEGMENTS, "condemnnados",
                          word_index=index) == \
        match_segments(SEGMENTS, "condemnnados")


def test_declared_caps_refuse_the_whole_work_never_part_of_it(monkeypatch):
    monkeypatch.setattr(fulltext, "MAX_WORD_INDEX_TOKENS_PER_WORK", 5)
    assert build_word_index(SEGMENTS) is None
    monkeypatch.setattr(fulltext, "MAX_WORD_INDEX_TOKENS_PER_WORK",
                        120_000)
    monkeypatch.setattr(fulltext,
                        "MAX_WORD_INDEX_RAW_WORDS_PER_WORK", 5)
    assert build_word_index(SEGMENTS) is None
    assert build_word_index([("", "")]) == {}


def _slice_walk(text, parsed, surfaces, counts, limit):
    """The passage walk as it stood before positions: every anchor
    re-running every other word's pattern over its own slice. The
    oracle the faster walk is held against."""
    anchor = min(parsed.terms, key=lambda t: counts.get(t, 0))
    others = [(term, _token_pattern(surfaces[term]))
              for term in parsed.terms if term != anchor]
    anchors = _spans(_token_pattern(surfaces[anchor]), text,
                     MAX_ANCHORS_EXAMINED)
    passages = []
    for start, end in anchors:
        if passages and start < passages[-1][1]:
            continue
        low = max(0, start - PASSAGE_WINDOW_CHARS)
        high = min(len(text), end + PASSAGE_WINDOW_CHARS)
        span = [start, end]
        for _term, pattern in others:
            near = _spans(pattern, text[low:high]) if pattern else []
            if not near:
                break
            best = min(near, key=lambda s: abs(low + s[0] - start))
            span[0] = min(span[0], low + best[0])
            span[1] = max(span[1], low + best[1])
        else:
            passages.append(tuple(span))
            if len(passages) >= limit:
                return passages
    return passages or anchors[:limit]


def test_positions_walk_returns_the_slice_walks_passages():
    rng = random.Random(20261218)
    words = ("de a o casa farol mar janela que e do da em um para "
             "ressaca olhos teoria").split()
    queries = ["casa farol mar", "de a o que e do",
               "olhos ressaca casa janela",
               "de a o casa farol mar janela que e do da em"]
    for size in (300, 2_000, 9_000):
        for _trial in range(6):
            text = " ".join(rng.choice(words) for _ in range(size))
            for query in queries:
                parsed = parse_full_text_query(query)
                counts, surfaces = _scan_tokens(
                    [("", text)], set(parsed.tokens))
                if any(not counts.get(t) for t in parsed.tokens):
                    continue
                for limit in (1, 7, MAX_ANCHORS_EXAMINED):
                    assert _passages(text, parsed, surfaces, counts,
                                     limit) == _slice_walk(
                        text, parsed, surfaces, counts, limit), \
                        (size, query, limit)


def test_window_cuts_answer_as_the_slice_always_did():
    # A spelling exactly at the window's cut, joined in the text
    # to a longer word: the slice could not see that letter, and
    # the positions walk reproduces its answer instead of quietly
    # changing what a passage is.
    parsed = parse_full_text_query("farol casa mar")
    surfaces = {"farol": {"farol"}, "casa": {"casa"}, "mar": {"mar"}}
    counts = {"farol": 1, "casa": 9, "mar": 9}
    # low cut: "zcasa", the anchor 500 chars after the c.
    text = "zcasa" + " " * 496 + "farol mar"
    assert text.index("farol") - PASSAGE_WINDOW_CHARS == 1
    assert _passages(text, parsed, surfaces, counts, 10) == \
        _slice_walk(text, parsed, surfaces, counts, 10) != []
    # high cut: "casaz", the window ending after the a.
    text = "mar farol" + " " * 496 + "casaz resto"
    end = text.index("farol") + len("farol")
    assert end + PASSAGE_WINDOW_CHARS == text.index("casaz") + 4
    assert _passages(text, parsed, surfaces, counts, 10) == \
        _slice_walk(text, parsed, surfaces, counts, 10) != []


def _shelf(texts):
    node, curator = Node(name="wi"), Identity.generate()
    for title, text in texts:
        node.add_work(text.encode(), curator, title=title,
                      author="Autora Exemplo", language="pt",
                      license="Public domain", format="txt")
    return node


def test_node_warm_search_progress_and_unprepared():
    node = _shelf([("Um", "a theoria da casa. " * 50),
                   ("Dois", "o farol e o mar. " * 50)])
    works, size = node.full_text_unprepared()
    assert works == 2 and size > 0
    seen = []
    first = node.search_full_text(
        "teoria", progress=lambda *call: seen.append(call))
    assert [(h.record.title, h.occurrences) for h in first.hits] == \
        [("Um", 50)]
    assert seen[0] == ("reading", 0, 2, "Dois")
    assert ("reading", 2, 2, "") in seen
    assert seen[-1] == ("searching", 2, 2, "")
    assert node.full_text_unprepared() == (0, 0)
    warm = node.search_full_text("teoria")
    assert [(h.record.title, h.occurrences, h.snippet, h.kind)
            for h in warm.hits] == \
        [(h.record.title, h.occurrences, h.snippet, h.kind)
         for h in first.hits]
    assert node.search_full_text("zxqwvkj").hits == []


def test_a_cut_work_never_answers_from_the_whole_books_index(monkeypatch):
    node = _shelf([("Gigante", "farol " * 1_000)])
    assert node.search_full_text("farol").hits[0].occurrences == 1_000
    monkeypatch.setattr(node_module, "MAX_TOTAL_TEXT_CHARS", 600)
    report = node.search_full_text("farol")
    # The count is of what was searched, named partial -- not the
    # whole book's thousand wearing a partial's clothes.
    assert report.hits[0].occurrences == 100
    assert [r.title for r in report.partial] == ["Gigante"]


def test_damage_drops_the_word_index_with_the_work():
    node = _shelf([("Íntegro", "farol íntegro " * 20)])
    assert node.search_full_text("farol").hits
    assert node._word_indexes
    node.chunks[next(iter(node.chunks))] = b"bytes adulterados"
    report = node.search_full_text("farol")
    assert report.hits == [] and report.skipped == 1
    assert node._word_indexes == {}
