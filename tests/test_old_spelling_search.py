"""Today's spelling finds an old edition's words; the book is
never rewritten.

Measured on the bundled shelf before this (38 Portuguese books,
2,386,818 words, counts checked by an independent token count of
the extracted text): "teoria" found nothing in Papéis Avulsos,
which prints theoria 20 times; "ele", "janela", and "bela" found
nothing in Os Maias (elle 1,240, janella 66, bella 81); "ano" and
"ação" nothing in Memórias Póstumas (anno 8, acção 10); "pai"
nothing in Dom Casmurro (pae 74); "Iaiá" nothing in Iaiá Garcia
itself (Yaya 346); "ontem" nothing in Memorial de Aires (hontem
65); "farmácia" nothing anywhere (pharmacia in twelve books).
The zero was honest and useless: the shelf is old editions, and a
reader types today's spelling.

Old Portuguese spelling now folds in the comparison only -- the
same function on the query and on the book's words, in the one
core the shelf search and the search inside the book being read
share -- so the old spelling typed on purpose works too, a quoted
phrase is the same sentence in either spelling (contiguity and
order still promised), every occurrence is counted once, and the
passage, snippet, and painted word are the edition's own. The
rules and their known collisions are stated in fulltext.py; this
file pins the pairs that must meet, the pairs that must never,
and the declared misses, so a wider rule cannot slip in quietly.
"""

from cypherlibrary import Identity, Node
from cypherlibrary.fulltext import (
    INDEX_FORMAT, FullTextIndex, match_segments, occurrences_in_text,
    passage_word_spans,
)
from cypherlibrary.reader import Reader


def count(text, query):
    hit = match_segments([("", text)], query)
    return None if hit is None else hit[2]


# (printed then, typed today) -- every pair counted on the real
# shelf, none invented.
PAIRS = [
    ("theoria", "teoria"), ("theatro", "teatro"),
    ("thesouro", "tesouro"), ("sympathia", "simpatia"),
    ("catholico", "católico"), ("enthusiasmo", "entusiasmo"),
    ("Jacintho", "Jacinto"), ("pharmacia", "farmácia"),
    ("philosophia", "filosofia"), ("physica", "física"),
    ("sopha", "sofá"), ("rhetorica", "retórica"),
    ("rhythmo", "ritmo"), ("Christo", "Cristo"),
    ("chronica", "crônica"), ("scena", "cena"),
    ("sciencia", "ciência"), ("sceptico", "cético"),
    ("typo", "tipo"), ("mysterio", "mistério"), ("lyra", "lira"),
    ("Pery", "Peri"), ("ahi", "aí"), ("cahir", "cair"),
    ("comprehender", "compreender"), ("facto", "fato"),
    ("projecto", "projeto"), ("escripto", "escrito"),
    ("optimo", "ótimo"), ("subtil", "sutil"), ("somno", "sono"),
    ("hymno", "hino"), ("columna", "coluna"),
    ("comnosco", "conosco"), ("emfim", "enfim"),
    ("comtigo", "contigo"), ("assumpto", "assunto"),
    ("prompto", "pronto"), ("elle", "ele"), ("janella", "janela"),
    ("bella", "bela"), ("anno", "ano"), ("acção", "ação"),
    ("effeito", "efeito"), ("commum", "comum"),
    ("apparecer", "aparecer"), ("attencao", "atenção"),
    ("abbade", "abade"), ("suggestao", "sugestão"),
    ("paiz", "país"), ("atraz", "atrás"), ("quiz", "quis"),
    ("portuguez", "português"), ("idéa", "ideia"),
    ("aldea", "aldeia"), ("céo", "céu"), ("chapeo", "chapéu"),
    ("seo", "seu"), ("respondeo", "respondeu"), ("pae", "pai"),
    ("vae", "vai"), ("cousa", "coisa"), ("dous", "dois"),
    ("hontem", "ontem"), ("hombros", "ombros"), ("hum", "um"),
    ("herva", "erva"), ("edade", "idade"), ("egreja", "igreja"),
    ("Yaya", "Iaiá"), ("foy", "foi"), ("rey", "rei"),
    ("mezes", "meses"), ("apezar", "apesar"), ("azas", "asas"),
    ("Brazil", "Brasil"), ("tam", "tão"),
]


def test_todays_spelling_finds_the_old_edition():
    for printed, typed in PAIRS:
        text = f"Antes {printed} depois, e outra vez {printed}."
        assert count(text, typed) == 2, (printed, typed)


def test_the_old_spelling_typed_on_purpose_works_too():
    # The same function folds both sides, so neither spelling is
    # the privileged one, and a book mixing editions' habits (Os
    # Maias prints emfim 190 times and enfim once) counts every
    # occurrence once, never twice and never one spelling only.
    for printed, typed in PAIRS:
        assert count(f"Só {typed} aqui.", printed) == 1, (printed, typed)
    assert count("emfim emfim enfim", "enfim") == 3
    assert count("emfim emfim enfim", "emfim") == 3
    assert count("bella bela Bella", "bela") == 3
    assert count("bella bela Bella", "bela bella") == 3
    assert count("a theoria e a teoria", "teoria") == 2


def test_the_text_shown_is_the_editions_own():
    text = ("A theoria do medalhão, disse elle junto á janella "
            "da pharmacia.")
    hit = match_segments([("Capitulo I", text)], "teoria")
    assert hit is not None and "theoria do medalhão" in hit[0]
    assert "teoria do" not in hit[0]
    spans, more, _exact, _capped = occurrences_in_text(
        text, "janela", 10)
    assert not more and len(spans) == 1
    assert text[spans[0][0]:spans[0][1]] == "janella"
    # Loose words paint the words themselves, in their own spelling.
    spans, *_ = occurrences_in_text(text, "ele janela", 10)
    painted = passage_word_spans(text, "ele janela", spans[0])
    assert [text[start:end] for start, end in painted] == \
        ["elle", "janella"]


def test_a_quoted_phrase_is_the_same_sentence_in_either_spelling():
    # Accents never mattered inside quotes; a spelling is not a
    # different sentence. Contiguity and order are still the
    # promise, and they still bite.
    text = "THEORIA DO MEDALHÃO. E depois a theoria, sem medalhão."
    assert count(text, '"teoria do medalhão"') == 1
    assert count(text, '"theoria do medalhao"') == 1
    assert count("a theoria longe do medalhão",
                 '"teoria do medalhão"') is None
    assert count("medalhão do theoria",
                 '"teoria do medalhão"') is None


def test_zero_stays_honest_and_there_is_still_no_stemming():
    text = "A theoria e a pharmacia da bella casa."
    assert count(text, "zebraquimera") is None
    assert count(text, "teorias") is None
    assert count("as ressacas do mar", "ressaca") is None
    assert count("CAPITULO UM", "Capitú") is None
    assert count(text, "teoria zebraquimera") is None


def test_distinct_words_are_never_merged():
    # rr and ss are modern and meaning-bearing; a double at a
    # word's end, a short th, a thr, a p after a, a z between
    # vowels, and a plural -aes are all refused for these pairs.
    # The same shelf holds English books, so their common words
    # are pinned here too (War and Peace, counted independently:
    # the 34,737, three 277, tree 30, off 431, of 15,013, and the
    # search returned exactly those, before and after).
    pairs = [
        ("carro", "caro"), ("serra", "sera"), ("passo", "paso"),
        ("massa", "masa"), ("off", "of"), ("inn", "in"),
        ("all", "al"), ("the", "te"), ("that", "tat"),
        ("this", "tis"), ("with", "wit"), ("then", "ten"),
        ("than", "tan"), ("bath", "bat"), ("thick", "tick"),
        ("three", "tree"), ("through", "trough"),
        ("thread", "tread"), ("threat", "treat"),
        ("apto", "ato"), ("rapto", "rato"), ("captar", "catar"),
        ("doze", "dose"), ("cozer", "coser"), ("mães", "mais"),
        ("pães", "pais"), ("hora", "ora"), ("pay", "pai"),
        ("day", "dai"), ("nascer", "nacer"),
        ("consciência", "conciência"),
    ]
    for printed, other in pairs:
        assert count(f"Só {printed} {printed} aqui.", other) is None, \
            (printed, other)
        assert count(f"Só {printed} {printed} aqui.", printed) == 2


def test_brazileiro_and_ingleza_now_fold_by_the_whole_word_table():
    # Decided with the catalog-spelling slice (design 2026-12-18
    # 22:12, section 2.1): whole-word table entries are exactly
    # for unambiguous forms like these, so they fold in full-text
    # search too -- brazileiro left the declared-miss list below.
    assert count("O brazileiro antigo.", "brasileiro") == 1
    assert count("A lingua ingleza antiga.", "inglesa") == 1


def test_the_declared_misses_and_collisions_stay_declared():
    # Refused rather than guessed at: thr would merge through and
    # trough, -oe would take põe, -aes would take mais and pais,
    # ch is a modern sound, and a p after a keeps apto from ato.
    for printed, typed in [("throno", "trono"), ("thema", "tema"),
                           ("heroe", "herói"),
                           ("jornaes", "jornais"),
                           ("machina", "máquina"),
                           ("chimica", "química"), ("echo", "eco"),
                           ("baptista", "batista"),
                           ("asthma", "asma")]:
        assert count(f"O {printed} antigo.", typed) is None, printed
    # And the collisions chosen with open eyes, small against the
    # words recovered and stated in fulltext.py: the passage
    # always prints the book's own spelling, so a reader sees
    # what was actually found.
    hit = match_segments([("", "O pacto foi sellado.")], "pato")
    assert hit is not None and "pacto" in hit[0]
    assert count("Uma área vasta.", "areia") == 1
    assert count("A Bahia antiga.", "baía") == 1


def test_an_ascii_book_is_not_skipped_for_printing_the_old_word():
    # A chunk of plain ASCII used to be skipped whole when the
    # token itself did not stand in it; teoria does not stand in a
    # chunk printing theoria. Every rule and the whole-word table
    # must survive that skip, in text with no accent anywhere.
    for printed, typed in [
            ("theoria", "teoria"), ("pharmacia", "farmacia"),
            ("scena", "cena"), ("idea", "ideia"), ("pae", "pai"),
            ("ceo", "ceu"), ("somno", "sono"), ("emfim", "enfim"),
            ("assumpto", "assunto"), ("Christo", "cristo"),
            ("rhythmo", "ritmo"), ("escripto", "escrito"),
            ("facto", "fato"), ("subtil", "sutil"),
            ("hontem", "ontem"), ("cousa", "coisa"),
            ("egreja", "igreja"), ("yaya", "iaia"),
            ("hum", "um"), ("foy", "foi"), ("cahir", "cair"),
            ("janella", "janela"), ("paiz", "pais"),
            ("sympathia", "simpatia"), ("hymno", "hino")]:
        text = f"plain ascii words and {printed} among them here"
        assert text.isascii()
        assert count(text, typed) == 1, (printed, typed)
    assert count("the quick brown fox through the forest",
                 "teoria") is None


def test_a_hostile_run_of_one_letter_stays_linear():
    # Reproduced while building this: a word of a million and a
    # half b's made the doubled-consonant rule backtrack through
    # all of them at every position, and the ASCII chunk skip
    # retry its pattern at every letter. A word that long is not a
    # spelling, runs in the skip are bounded, and the skip asks
    # for whole words, as the matching does.
    import time
    start = time.monotonic()
    assert count("b" * 1_500_000, "biblioteca") is None
    assert count("b" * 1_500_000 + " theoria", "teoria") == 1
    assert count("th" * 750_000, "teoria") is None
    assert time.monotonic() - start < 3.0


def test_a_modern_book_answers_exactly_as_before():
    # Hand-counted, no old spelling anywhere: folding must change
    # nothing a modern book says, common words included.
    text = ("A casa da janela aberta. Ele olhou a casa, a janela "
            "e o carro na serra. De manhã, de novo, o pai chegou "
            "de trem com o livro de teoria e a ideia nova. "
            "Capitú, olhos de ressaca, olhos de ressaca.")
    expected = {"casa": 2, "janela": 2, "ele": 1, "carro": 1,
                "serra": 1, "de": 6, "pai": 1, "teoria": 1,
                "ideia": 1, "capitu": 1, "ressaca": 2,
                "caro": None, "sera": None, "teorias": None}
    for query, wanted in expected.items():
        assert count(text, query) == wanted, query
    assert count(text, '"olhos de ressaca"') == 2


def test_the_shelf_search_and_the_book_being_read_share_it():
    node = Node(name="old-spelling")
    record = node.add_work(
        ("A theoria do medalhão. Elle abriu a janella da "
         "pharmacia, emfim.\n").encode(),
        Identity.generate(), title="Edição antiga",
        author="Autora Exemplo", language="pt",
        license="Public domain", format="txt")
    report = node.search_full_text("teoria")
    assert len(report.hits) == 1
    assert "theoria do medalhão" in report.hits[0].snippet
    assert node.search_full_text("farmácia").hits
    page = Reader(node).read_page(
        record.work_id, find="janela").decode()
    assert "janella" in page
    assert "does not appear in this book" not in page


def test_the_persisted_index_still_holds_the_original_text(tmp_path):
    # Folding happens at query time, so the index keeps the
    # extracted text itself, and a shelf indexed before this
    # search existed is searched correctly by it. (/4 moved for
    # another truth entirely: an entry carries whether its book
    # was read only in part, so a cached cut never searches as
    # whole -- the words kept are still the edition's own. /5
    # stores each work as a compressed authenticated blob, so
    # the plain words no longer sit in the file; what must hold
    # is that reopening gives the original text back exactly.
    # /6 adds the persisted word index under the same MAC; the
    # text an entry gives back is unchanged.)
    assert INDEX_FORMAT == "cypherlibrary-fulltext-index/6"
    work_id = "cl1-" + "0" * 63 + "1"
    segments = [("I", "A theoria e a janella da pharmacia.")]
    index = FullTextIndex(tmp_path)
    index.put(work_id, "txt", segments)
    index.save_if_dirty()
    assert FullTextIndex(tmp_path).get(work_id, "txt") == segments
    assert count(segments[0][1], "teoria") == 1
