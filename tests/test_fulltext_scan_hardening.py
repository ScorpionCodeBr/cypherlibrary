"""Full-text scan bounds: the budget binds inside one work, and
matching does not fold every word in Python.

Reproduced before the fix: a 32 MiB TXT of small repeated words —
inside the 64 MiB per-work cap, past the 20M-character scan budget
and the index cap, so never cached — cost ~23 seconds on every
full-text search, because the budget was only checked between
works and every word was folded one by one.
"""

import time

from cypherlibrary import Identity, Node
from cypherlibrary.fulltext import (
    MAX_TOTAL_TEXT_CHARS,
    match_segments,
    truncate_segments,
)
from cypherlibrary.search import _tokens

def naive_match(segments, query):
    """Whole words, counted the slow obvious way, as the
    differential reference. The pre-0.5.1 matcher matched word
    fragments ("Capitú" found CAPITULO in every book); the fast
    matcher must now agree with whole-word counting, and in this
    fixture every query's words meet in the first segment that
    holds them all, which is the segment shown."""
    from collections import Counter
    query_tokens = set(_tokens(query)[:16])
    if not query_tokens:
        return None
    total = Counter()
    location = None
    for where, text in segments:
        words = Counter(_tokens(text))
        total.update(words)
        if location is None and query_tokens <= set(words):
            location = where
    if any(not total[token] for token in query_tokens):
        return None
    return location, sum(total[token] for token in query_tokens)


def test_match_agrees_with_naive_scan():
    segments = [
        ("Capítulo Um", "A biblioteca não tem dono. Biblioteca livre, "
                        "AÇÃO e coração; biblioteca-biblioteca."),
        ("Capítulo Dois", "Só farol e maré. " * 50 + "biblioteca"),
        ("", "palavra\xa0separada por espaço duro e\ttabulação\nnova linha"),
        ("Grego", "Ο Σίσυφος e o λόγος grego"),
    ]
    for query in ("biblioteca", "biblioteca nao", "acao coracao",
                  "farol mare", "separada tabulação", "λόγος",
                  "biblioteca inexistente", ""):
        expected = naive_match(segments, query)
        result = match_segments(segments, query)
        if expected is None:
            assert result is None, query
        else:
            assert result is not None, query
            assert result[1] == expected[0], query
            if len(set(_tokens(query))) == 1:
                # One word is counted exactly, as the naive scan does.
                assert result[2] == expected[1], query
            else:
                # Several words are never summed into a fake
                # relevance number: the count is the exact phrase
                # or the passages where they meet, never the
                # common words added together.
                assert result[4] in ("exact", "near", "scattered")
                assert result[2] < expected[1], query


def test_match_across_chunk_boundaries_and_huge_word():
    # A match just past a chunk boundary, and one after a single
    # word longer than a chunk: neither may be split or missed.
    # A word buried inside that giant word is not a word of the
    # book, and whole-word matching must not invent it.
    text = "a " * 600_000 + "biblioteca " + "b" * 1_500_000 + " farol"
    result = match_segments([("", text)], "biblioteca farol")
    assert result is not None
    # A million and a half characters apart is no passage: found,
    # honestly scattered, with no invented occurrence count.
    assert result[4] == "scattered" and result[2] == 0
    assert "biblioteca" in result[0]
    assert match_segments([("", "b" * 1_500_000 + "farol")],
                          "farol") is None


def test_repeated_small_words_match_fast():
    text = "a " * 8_000_000  # 16M characters, inside the scan budget
    start = time.monotonic()
    assert match_segments([("", text)], "biblioteca") is None
    # The per-word fold took ~12s here; chunked counting is C-speed.
    assert time.monotonic() - start < 3.0


def test_truncate_segments_cuts_to_budget():
    segments = [("um", "12345"), ("dois", "67890"), ("três", "abc")]
    kept, cut = truncate_segments(segments, 7)
    assert cut and kept == [("um", "12345"), ("dois", "67")]
    kept, cut = truncate_segments(segments, 13)
    assert not cut and kept == segments
    kept, cut = truncate_segments(segments, 0)
    assert cut and kept == []


def test_scan_budget_binds_inside_one_oversized_txt():
    node, curator = Node(name="ft"), Identity.generate()
    # One TXT past the whole scan budget: the token at the end is
    # beyond the searched part, the token at the start is inside it,
    # and both searches must say the scan stopped early instead of
    # silently searching (or silently missing) the whole work.
    data = (b"palavra " + b"a " * (MAX_TOTAL_TEXT_CHARS // 2)
            + b"alvo")
    node.add_work(data, curator, title="Grande", author="Autora",
                  language="pt", license="Public domain", format="txt")
    report = node.search_full_text("alvo")
    assert report.hits == []
    assert report.truncated
    report = node.search_full_text("palavra")
    assert [h.record.title for h in report.hits] == ["Grande"]
    assert report.truncated
