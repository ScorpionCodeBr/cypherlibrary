"""Combining marks are a class in a pattern, never their length.

Folding deletes combining marks, so one word under fifteen
thousand of them, in 256 spellings, sat inside every declared cap
and compiled a literal alternation for 19.9 seconds of CPU and
423 MB -- again per query shape, again per session, and with no
cap at all on the scan path, where the same shape projected to
minutes. A spelling now enters a pattern as its skeleton plus the
deleted marks seen per gap: exact (a matched whole word folds to
the word counted, the grapheme joiner included in neither), every
mark spelling findable including ones the surface cap dropped,
and a declared pattern budget behind it for skeleton bulk itself.
The snippet keeps its cap too, a long word cut with the cut marked,
never spliced.
"""

from cypherlibrary import fulltext
from cypherlibrary.fulltext import (
    MAX_PATTERN_CHARS,
    MAX_SNIPPET_CHARS,
    _passages,
    _scan_tokens,
    _token_pattern,
    build_word_index,
    find_passages,
    match_segments,
    occurrences_in_text,
    parse_full_text_query,
)

MARK = "́"


def _hostile(count=256, base=3000):
    return " ".join("casa" + MARK * (base + i)
                    for i in range(count)) + " fim"


def test_mark_runs_cost_a_class_not_their_length():
    text = _hostile()
    counts, surfaces = _scan_tokens([("", text)], {"casa"})
    assert counts["casa"] == 256
    assert sum(len(s) for s in surfaces["casa"]) > 700_000
    pattern = _token_pattern(surfaces["casa"])
    assert len(pattern.pattern) < 120
    # Every spelling is a passage, in the shelf search, the phrase,
    # the loose words, and the book's own occurrence list.
    for query, expected in (("casa", 256), ('"casa fim"', 1),
                            ("casa fim", 1)):
        snippet, _where, number, _rank, _kind = match_segments(
            [("", text)], query)
        assert number == expected, query
        assert len(snippet) <= MAX_SNIPPET_CHARS + 2, query
    spans, more, _exact, _capped = occurrences_in_text(text, "casa", 300)
    assert len(spans) == 256 and not more
    assert spans[0] == (0, 3004)
    spans, _more = find_passages(text, '"casa fim"', 10)
    assert len(spans) == 1 and spans[0][1] == len(text)


def test_the_word_index_path_answers_the_same():
    text = _hostile()
    index = build_word_index([("", text)])
    assert index is not None
    for query in ("casa", '"casa fim"', "casa fim", "fim"):
        assert match_segments([("", text)], query, word_index=index) == \
            match_segments([("", text)], query), query


def test_only_marks_folding_deletes_are_marks():
    # The grapheme joiner folds to itself: that word was never
    # counted as casa and a pattern must not find it. The halfwidth
    # voiced mark vanishes, however long its run, and a word under
    # the whole mark alphabet is still the word.
    alphabet = "".join(chr(c) for c in range(0x300, 0x36F)
                       if chr(c) != "͏")
    text = ("ca" + alphabet * 50 + "sa casa͏ "
            "casa" + "ﾞ" * 5000 + " fim")
    snippet, _w, number, _r, _k = match_segments([("", text)], "casa")
    assert number == 2
    spans, _m, _e, _c = occurrences_in_text(text, "casa", 10)
    assert len(spans) == 2
    assert "͏" not in text[spans[0][0]:spans[0][1]]
    assert len(snippet) <= MAX_SNIPPET_CHARS + 2


def test_a_spelling_the_surface_cap_dropped_is_still_found():
    # 399 mark spellings, 256 kept, and the only phrase stands on
    # the last one: the literal alternation counted the words and
    # silently lost the phrase.
    text = " ".join("casa" + MARK * i for i in range(1, 400)) + " fim"
    assert match_segments([("", text)], "casa")[2] == 399
    result = match_segments([("", text)], '"casa fim"')
    assert result is not None and result[2] == 1


def test_skeleton_bulk_has_a_declared_budget_and_exact_counts():
    variants = set()
    for i in range(256):
        word = list("a" * 2000)
        for bit in range(8):
            if i >> bit & 1:
                word[bit * 200] = "A"
        variants.add("".join(word))
    pattern = _token_pattern(variants)
    assert pattern is not None
    assert len(pattern.pattern) <= MAX_PATTERN_CHARS + 200
    text = " ".join(sorted(variants))
    snippet, _w, number, _r, _k = match_segments(
        [("", text)], "a" * 2000)
    assert number == 256  # counted whole, cap or no cap
    assert len(snippet) <= MAX_SNIPPET_CHARS + 2


def test_ordinary_accents_and_old_spelling_are_unchanged():
    text = ("A água e a água e a agua. A theoria do pae, "
            "Capitú e Capitú, casa ́ fim.")
    for query, expected in (("agua", 3), ("teoria", 1), ("pai", 1),
                            ("Capitú", 2), ('"casa fim"', 1)):
        assert match_segments([("", text)], query)[2] == expected, query
    spans, _m, _e, _c = occurrences_in_text(text, "agua", 10)
    assert [text[low:high] for low, high in spans] == \
        ["água", "água", "agua"]


def test_the_combined_passage_walk_owns_words_by_skeleton():
    # Common loose words take the positions walk; a mark spelling
    # standing there answers its term, not a key error.
    text = ("casa" + MARK + " homem tempo outro " * 1) * 400
    parsed = parse_full_text_query("casa homem tempo")
    counts, surfaces = _scan_tokens([("", text)], set(parsed.tokens))
    spans = _passages(text, parsed, surfaces, counts, 5)
    assert spans and "homem" in text[spans[0][0]:spans[0][1]]


def test_a_wide_snippet_shrinks_its_surroundings_not_its_words():
    filler = "palavra comum da casa antiga " * 4
    text = ("amor " + filler + "morte " + filler
            + "vida " + filler + "coração fim")
    snippet, _w, _n, _r, kind = match_segments(
        [("", text)], "amor morte vida coração")
    assert kind == "near"
    assert len(snippet) <= MAX_SNIPPET_CHARS + 2
    for word in ("amor", "morte", "vida", "coração"):
        assert word in snippet


def test_a_giant_word_is_cut_marked_never_spliced():
    text = "antes casa" + MARK * 15000 + " depois do fim"
    snippet = match_segments([("", text)], "casa")[0]
    assert len(snippet) <= MAX_SNIPPET_CHARS + 2
    # The cut shows as a spaced ellipsis, an omission; the book's
    # word is not reassembled from a head and a tail.
    assert " …" in snippet
    assert snippet.count(MARK) <= 32
    assert fulltext._skeleton("casa" + MARK * 9) == "casa"
