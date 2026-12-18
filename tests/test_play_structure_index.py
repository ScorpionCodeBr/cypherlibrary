"""A play is indexed by its acts and scenes, not its speeches.

Reproduced on the bundled A Morgadinha de Val-D'Amores (a comedy
in three acts plus a farce): the edition sets every speaker's cue
as an ``h4``, so the heading index carried 688 entries -- a
"chapter" per speech, one name 73 times, the scenes buried in
it, and the same list in the chapter selector. The reading was
never wrong, only the navigation: no block, word, or heading
changes here, a kept entry keeps the anchor the whole index gave
it (a place saved at a scene is that scene still; one saved at a
speech falls back to the saved percent, declared approximate,
never to a different chapter wearing its number), and a book
that does not itself declare scenes over a repeating level --
a novel of many short chapters, sonnets, a play whose cues are
paragraphs -- loses no entry at all.
"""

import time
from pathlib import Path

from cypherlibrary import Identity, Node
from cypherlibrary.reader import (
    Reader, _play_division, _structural_play_index)

from test_epub_links import chapter, make_book

ROOT = Path(__file__).resolve().parent.parent
ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII")


def showing(data, title="A Peca", author="Autora"):
    node = Node(name="play-index")
    record = node.add_work(
        data, Identity.generate(), title=title, author=author,
        format="epub", language="pt", license="Public domain")
    return Reader(node)._epub_body(data, record.work_id)


def play_book(scenes=4, speeches=8):
    body = "<h2>PERSONAGENS</h2><p>Ana, Bruno.</p>"
    for act in ("PRIMEIRO", "SEGUNDO"):
        body += f"<h1>ACTO {act}</h1>"
        for scene in range(scenes):
            body += (f"<h2>SCENA {ROMAN[scene]}</h2>"
                     f"<h3>ANA E BRUNO {act} {ROMAN[scene]}</h3>")
            for speech in range(speeches):
                who = "Ana" if speech % 2 == 0 else "Bruno (rindo)"
                body += (f"<h4>{who}</h4>"
                         f"<p>Fala {act} {scene} {speech}.</p>")
        body += "<h4>FIM DO ACTO.</h4>"
    return make_book([("c1", "peca.xhtml", chapter("A Peca", body))])


def test_a_division_is_only_what_the_heading_states():
    for label, kind in (
            ("ACTO PRIMEIRO", "act"), ("ACTO UNICO", "act"),
            ("Ato 2", "act"), ("ACT I", "act"),
            ("ACTE PREMIER", "act"), ("SCENA XII", "scene"),
            ("SCENA ULTIMA", "scene"), ("Cena 3", "scene"),
            ("SCENE I. Elsinore. A platform.", "scene"),
            ("Scena I do Auto", "scene"), ("QUADRO III", "scene")):
        assert _play_division(label) == kind, label
    for label in ("SCENE. Elsinore.", "COMEDIA EM TRES ACTOS",
                  "Cena intima", "Actos e factos", "Ana (na scena)",
                  "CAPITULO XII", "III", "Scena civil"):
        assert _play_division(label) is None, label


def test_a_synthetic_play_reads_whole_and_indexes_its_scenes():
    html, entries, total = showing(play_book())
    labels = [label for _, label, _ in entries]
    # 85 headings were indexed before (64 of them speeches);
    # the structure is 21, each scene with its cast.
    assert len(entries) == 21
    assert labels[:5] == [
        "PERSONAGENS", "ACTO PRIMEIRO", "SCENA I",
        "ANA E BRUNO PRIMEIRO I", "SCENA II"]
    assert "Ana" not in labels and "Bruno (rindo)" not in labels
    assert labels.count("FIM DO ACTO.") == 2
    # Anchors are the whole index's own numbers, unmoved: the
    # second scene was the thirteenth heading and still is.
    assert [anchor for anchor, _, _ in entries][:5] == [
        "titulo-1", "titulo-2", "titulo-3", "titulo-4",
        "titulo-13"]
    assert entries[-1][0] == "titulo-85"
    # A repeated scene is named by its act in the index itself.
    assert "ACTO SEGUNDO · SCENA I" in html
    assert "ACTO PRIMEIRO · SCENA I" in html
    # Every speech still reads, cue and words, in order.
    for words in ("Fala PRIMEIRO 0 0.", "Fala PRIMEIRO 3 7.",
                  "Fala SEGUNDO 0 0.", "Fala SEGUNDO 3 7."):
        assert words in html
    assert html.index("Fala PRIMEIRO 3 7.") < html.index(
        "Fala SEGUNDO 0 0.")
    assert total == 1947


def test_a_book_that_is_no_play_loses_no_entry():
    def entries(labels_levels):
        return [(object(), label, level, at * 100)
                for at, (label, level) in enumerate(labels_levels)]

    # Many short chapters, all at one deep level, some titles
    # repeated: no scenes declared, nothing touched.
    novel = entries(
        [(f"{number} — Um titulo", 4) for number in range(1, 151)]
        + [("FIM", 4)])
    assert _structural_play_index(novel) == list(
        enumerate(novel, 1))
    # Scenes over a deep level of unique subsections: deep is
    # not a speaker, so the subsections stay.
    sectioned = []
    for scene in range(8):
        sectioned.append((f"SCENA {ROMAN[scene]}", 2))
        sectioned += [(f"Nota {scene} {n} sobre o texto", 4)
                      for n in range(6)]
    sectioned = entries(sectioned)
    assert _structural_play_index(sectioned) == list(
        enumerate(sectioned, 1))
    # Too few scenes to call it a play on its own evidence.
    sketch = entries(
        [("SCENA I", 2), ("SCENA II", 2)]
        + [("Ana" if n % 2 else "Bruno", 4) for n in range(60)])
    assert _structural_play_index(sketch) == list(
        enumerate(sketch, 1))
    # A cast list per scene is one per scene, never speeches,
    # even when the same two people meet in every scene.
    cast = []
    for scene in range(8):
        cast += [(f"SCENA {ROMAN[scene]}", 2),
                 ("ANA E BRUNO", 3)]
        cast += [("Ana" if n % 2 else "Bruno", 4)
                 for n in range(8)]
    kept = _structural_play_index(entries(cast))
    assert [entry[1] for _, entry in kept].count(
        "ANA E BRUNO") == 8
    assert len(kept) == 16


def test_thousands_of_cues_cost_one_pass_and_no_index():
    # A hostile play: ten thousand speeches under eight scenes.
    # Extraction's own caps bound the book before this; the
    # index rule itself is one pass and a count, never a scan
    # per cue, and what survives is the structure alone.
    labels = []
    for scene in range(8):
        labels.append((f"SCENA {ROMAN[scene]}", 2))
        labels += [("Ana" if n % 2 else "Bruno (aparte)", 4)
                   for n in range(1250)]
    found = [(object(), label, level, at * 10)
             for at, (label, level) in enumerate(labels)]
    started = time.perf_counter()
    kept = _structural_play_index(found)
    elapsed = time.perf_counter() - started
    assert len(kept) == 8
    assert elapsed < 5, elapsed
    # The same shape as a real EPUB still reads whole.
    html, entries, _ = showing(play_book(scenes=4, speeches=250))
    assert len(entries) == 21
    assert "Fala SEGUNDO 3 249." in html


def test_the_bundled_comedy_indexes_acts_and_scenes():
    slug = ("a-morgadinha-de-val-d-amores-entre-a-flauta-e-a-"
            "viola")
    data = (ROOT / f"site/books/{slug}.epub").read_bytes()
    html, entries, total = showing(
        data, title="A Morgadinha de Val-D'Amores / Entre a "
                    "Flauta e a Viola",
        author="Camilo Castelo Branco")
    # 688 speech-chapters become the 119 divisions, casts, and
    # endings the edition itself states; the book's character
    # count is exactly what it was, because no word moved.
    assert len(entries) == 119
    assert total == 100835
    labels = [label for _, label, _ in entries]
    for part in ("ADVERTENCIA", "ACTO PRIMEIRO", "ACTO SEGUNDO",
                 "ACTO TERCEIRO", "SCENA ULTIMA",
                 "ENTRE A FLAUTA E A VIOLA", "ACTO UNICO",
                 "FIM DO PRIMEIRO ACTO.", "Scena I do Auto"):
        assert part in labels, part
    assert "Macario" not in labels and "Pantaleão" not in labels
    # The farce jumps X to XII, kept as found, and the last
    # entry keeps the anchor the whole index gave it.
    tail = labels[labels.index("ACTO UNICO"):]
    assert "SCENA XI" not in tail and "SCENA XII" in tail
    assert entries[5] == ("titulo-6", "SCENA I", entries[5][2])
    assert entries[-1][0] == "titulo-688"
    assert "ACTO SEGUNDO · SCENA I" in html
    # The speeches themselves read whole, cues included.
    assert "Macario" in html and "tem o seu Vigor Hugo" in html
    assert "Os direitos de representação das duas comedias" in html


def test_a_novel_and_a_paragraph_cue_play_are_unchanged():
    # Dom Casmurro: 151 entries, nearly all short chapters at
    # one deep level -- the book a counter would have cut.
    data = (ROOT / "site/books/dom-casmurro.epub").read_bytes()
    _, entries, total = showing(
        data, title="Dom Casmurro", author="Machado de Assis")
    assert len(entries) == 151 and total == 375163
    assert entries[-1][0] == "titulo-151"
    # Hamlet declares acts and scenes, but its cues are
    # paragraphs: its 29 entries are already its structure.
    data = (ROOT / "site/books/hamlet.epub").read_bytes()
    _, entries, total = showing(
        data, title="Hamlet", author="William Shakespeare")
    assert len(entries) == 29 and total == 174270
    assert entries[-1][0] == "titulo-29"
