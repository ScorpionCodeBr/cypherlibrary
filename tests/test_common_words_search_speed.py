"""Common words searched together answer as fast as they should.

Measured on the bundled shelf (46 works, 14.4M characters, warm):
one word 0.06 seconds of CPU, three common loose words 1.95. The
word index had already answered where the words are not; the rest
was the passage machinery asking a lookbehind-and-alternation
pattern about every character of every segment -- 0.85 seconds
for the anchor word, 0.80 for the exact phrase. Literal spellings
are now found by literal search and a phrase is asked about only
where it can start (see ``_literal_spellings``), 0.23 seconds for
the same three words, with the pattern itself kept for deleted
marks, dropped spellings and dense texts.

No clock is asserted here: a busy computer is not a defect. What
is held is the equivalence that makes the cheaper road honest --
the pattern road itself, forced back, is the oracle, and every
answer (snippet, place, count, kind, rank, passages, occurrences)
must be the same -- and that the cheaper road is really taken
where it should be, and refused where it would be the slow one.
"""

import random

from cypherlibrary import fulltext as ft

WORDS = ("casa Casa CASA homem Homem tempo de que não Não ele elle "
         "janela janella bela bella ano anno pai pae teoria theoria "
         "ação acção rua livro olhos ressaca a o e um para com se "
         "no da do em").split()
SEPS = [" ", " ", " ", ". ", ", ", "\n", " — ", "_", "; ", "... "]


def corpus():
    rng = random.Random(1752)
    texts = ["".join(rng.choice(WORDS) + rng.choice(SEPS)
                     for _ in range(rng.choice([20, 200, 2000])))
             for _ in range(24)]
    texts += [
        "casa_casa casa-casa (casa) casarão acasa casa\u0301 "
        "ca\u0301sa casa\u0301\u0301 tempo homem",
        "casa" + " " * 121 + "homem tempo casa" + " " * 120
        + "homem tempo",
        "de que não " * 300, "casa homem tempo " * 200,
        "casa " * 3000 + "homem tempo",
        "homem " + "x " * 400 + "casa tempo", "Tempo! CASA? Homem.",
        "elle janella bella theoria anno acção pae " * 50,
        "a o e de que não se no da do em um para com " * 100,
        "olhos de ressaca, olhos  de   ressaca; olhos-de-ressaca",
        "casa\thomem\ntempo\r\ncasa homem tempo",
        "zz casa homem " + "palavra " * 200 + "tempo zz",
        "casa\u0301 homem tempo " * 40,  # deleted marks: pattern road
    ]
    return texts


QUERIES = ["casa homem tempo", "de que nao", "ele janela bela",
           '"olhos de ressaca"', "casa", "ano acao pai teoria",
           "tempo casa", "a o e de que nao", "homem tempo casa de",
           "de o a que e do da em um para com nao"]


def answers(texts):
    out = {}
    for number, text in enumerate(texts):
        segments = [(f"cap {j}", text[k:k + 7000])
                    for j, k in enumerate(
                        range(0, max(1, len(text)), 7000))] \
            if number % 3 == 0 else [("", text)]
        for query in QUERIES:
            out[number, query] = (
                ft.match_segments(segments, query),
                ft.find_passages(text, query, limit=20),
                ft.occurrences_in_text(text, query, limit=20),
            )
    return out


def test_the_cheap_road_answers_exactly_what_the_pattern_did(
        monkeypatch):
    texts = corpus()
    cheap = answers(texts)
    # The oracle is the old road itself: no spelling is literal,
    # so every walk is the pattern walk that shipped before.
    monkeypatch.setattr(ft, "_literal_spellings",
                        lambda *args, **kwargs: None)
    assert answers(texts) == cheap


def test_literal_spans_are_the_patterns_spans_limits_included():
    texts = corpus()
    for surfaces in ({"casa", "Casa", "CASA"}, {"de"}, {"a", "A", "á"},
                     {"não", "Não"}, {"elle", "ele"}, set()):
        pattern = ft._token_pattern(surfaces)
        for text in texts:
            for limit in (None, 1, 3, 200):
                assert ft._token_spans(surfaces, text, limit) \
                    == ft._spans(pattern, text, limit)


def test_marks_and_dropped_spellings_keep_the_pattern():
    # A spelling under a deleted mark can stand in the book under
    # any run of its marks; a literal search would miss the runs
    # the surface list never kept, so it is never offered.
    assert ft._literal_spellings({"casa\u0301"}) is None
    assert ft._literal_spellings({"casa", "ca\u0301sa"}) is None
    assert ft._literal_spellings({"casa-tempo"}) is None
    assert ft._literal_spellings({"a", "A"}) is None  # one letter
    many = {f"palavra{number:05d}" for number in range(4000)}
    assert ft._literal_spellings(many) is None  # past the budget
    assert ft._literal_spellings({"casa", "Casa"}) is not None
    text = "casa\u0301\u0301\u0301 homem tempo casa homem tempo"
    spans, _more = ft.find_passages(text, "casa homem tempo")
    assert spans  # the mark run nobody listed still answers


def test_a_phrase_is_asked_where_it_can_start_and_density_refuses():
    surfaces = {"casa": {"casa", "Casa"}, "homem": {"homem"},
                "tempo": {"tempo"}}
    phrase = ("casa", "homem", "tempo")
    pattern = ft._phrase_pattern(phrase, surfaces)
    ordinary = ("muita palavra comum e rua e livro " * 400
                + "casa homem tempo " + "outra palavra " * 400)
    starts = ft._phrase_candidates(pattern, phrase, surfaces, ordinary)
    assert starts is not None and len(starts) < 5
    assert ft._phrase_count(pattern, phrase, surfaces, ordinary) \
        == (1, ft._spans(pattern, ordinary)[0])
    # One repeated sentence: candidates would be the slow road,
    # so the count stays in C and stays exact.
    dense = "casa homem tempo " * 20000
    assert ft._phrase_candidates(pattern, phrase, surfaces,
                                 dense) is None
    assert ft._phrase_count(pattern, phrase, surfaces, dense)[0] \
        == 20000
