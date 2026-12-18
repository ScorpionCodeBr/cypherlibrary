"""Mark here, in the chapter being read; "capítulo 55" understood.

Hidden clients on 0.23.0: marking the place meant an expedition to
the top or the end of a 71-thousand-word page and a list of 151
chapters, and the chapter form understood ``55`` but not the words
a person actually types, ``capítulo 55`` -- the edition sets its
chapters as a bare numeral (``LV``), so the named kind never
matched the unnamed label. Now each indexed chapter of the part
being read carries one small native button under its title, riding
the existing chapter route (server-side percent, note kept, local
only), put on the page as it is assembled so the kept showing and
its renderer stamp stay the book alone; and the asking is loosened
(``cap. 55``, ``capítulo nº LV``, ``55º capítulo``) while the
indexing, the signed-numeral refusal, and the other kinds stay
exactly as strict as they were.
"""

import http.client
import re
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary import reader as reader_module
from cypherlibrary.reader import Reader

from test_epub_links import chapter, make_book


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def shelf(data, title="Livro Nu"):
    node = Node(name="mark-here-1112")
    record = node.add_work(
        data, Identity.generate(), title=title, author="Ana Autora",
        format="epub", license="Public domain")
    return Reader(node), record


# Chapters as an old edition sets them: a bare Roman numeral in a
# heading of its own, the title right under it, no kind stated.
BARE = make_book([("c1", "livro.xhtml", chapter(
    "Livro",
    "<p>Abre o livro.</p>"
    "<h4>LIII</h4><h4>Antes</h4><p>Texto 53.</p>"
    "<h4>LIV</h4><h4>Vizinho</h4><p>Texto 54.</p>"
    "<h4>LV</h4><h4>Olhos de ressaca</h4><p>Texto 55.</p>"
    "<h4>LVI</h4><h4>Depois</h4><p>Texto 56.</p>"))])


def mark_forms(page):
    return re.findall(
        r'<form class="mark-here" action="([^"]+)" method="post">'
        r'<input type="hidden" name="token" value="([^"]+)">'
        r'<input type="hidden" name="chapter" value="(titulo-[0-9]+)">'
        r'<button type="submit" aria-label="([^"]+)">([^<]+)</button>'
        r"</form>", page)


def test_capitulo_55_in_the_words_a_person_types():
    reader, record = shelf(BARE)
    reader.read_page(record.work_id)
    for asked in ("55", "LV", "capítulo 55", "capitulo 55",
                  "Capítulo 55.", "cap. 55", "cap.55", "capitulo55",
                  "capítulo nº 55", "capítulo n.º 55",
                  "capítulo número 55", "capítulo LV", "o capítulo LV",
                  "ir ao capítulo 55", "vá para o capítulo 55",
                  "55º capítulo", "capítulo #55", "chapter 55",
                  "olhos de ressaca"):
        assert reader.chapter_jump(record.work_id, asked) == (
            "titulo-3", None), asked
    # What does not exist is said plainly, in Portuguese, with the
    # way back; another kind never becomes a chapter; a signed
    # numeral does not smuggle itself in under the looser words.
    for asked in ("capítulo 999", "capítulo 0", "parte 55",
                  "volume 55", "capítulo nº -55", "o capítulo -55",
                  "-55 capítulo", "capítulo +55", "capítulo IC",
                  "lixo"):
        anchor, page = reader.chapter_jump(record.work_id, asked)
        assert anchor is None, asked
        assert "Nenhum capítulo do índice deste livro" in page.decode()
        assert "Voltar ao livro" in page.decode()


def test_a_named_chapter_wins_and_a_repeated_one_is_a_choice():
    mixed = make_book([("c1", "livro.xhtml", chapter(
        "Livro",
        "<p>Abre.</p>"
        "<h5>CAPITULO XII</h5><h4>O nomeado</h4><p>Texto.</p>"
        "<h4>XII</h4><h4>O nu</h4><p>Texto.</p>"
        "<h3>Parte 12</h3><p>Texto da parte.</p>"
        "<h4>XIII</h4><h4>Treze nu</h4><p>Texto.</p>"))])
    reader, record = shelf(mixed, "Livro Misto")
    reader.read_page(record.work_id)
    jump = lambda q: reader.chapter_jump(record.work_id, q)  # noqa: E731
    assert jump("capítulo 12") == ("titulo-1", None)
    assert jump("12") == ("titulo-1", None)
    assert jump("parte 12") == ("titulo-3", None)
    assert jump("capítulo 13") == ("titulo-4", None)

    repeated = make_book([("c1", "livro.xhtml", chapter(
        "Livro",
        "<p>Abre.</p><h3>VOLUME I</h3><p>v1</p>"
        "<h4>III</h4><h4>Um tres</h4><p>Texto.</p>"
        "<h3>VOLUME II</h3><p>v2</p>"
        "<h4>III</h4><h4>Outro tres</h4><p>Texto.</p>"
        "<h4>IV</h4><h4>Quatro</h4><p>Texto.</p>"))])
    reader, record = shelf(repeated, "Livro Repetido")
    reader.read_page(record.work_id)
    anchor, page = reader.chapter_jump(record.work_id, "capítulo 3")
    assert anchor is None
    choice = page.decode()
    assert "Qual deles você quer?" in choice
    assert "Um tres" in choice and "Outro tres" in choice


def test_mark_here_under_each_chapter_and_nothing_else_moved():
    reader, record = shelf(BARE)
    page = reader.read_page(record.work_id).decode()
    forms = mark_forms(page)
    assert [form[2] for form in forms] == [
        "titulo-1", "titulo-2", "titulo-3", "titulo-4"]
    assert all(form[0] == f"/progress/{record.work_id}"
               for form in forms)
    assert all(form[4] == "Marcar aqui" for form in forms)
    # Named for its chapter, so 151 buttons are not 151 identical
    # stops for the keyboard or a screen reader.
    assert forms[2][3] == ("Marcar aqui: salvar o seu lugar em "
                           "LV — Olhos de ressaca")
    # Under the whole chapter opening, never between the numeral
    # and its title, and never inside a heading: anchors, index,
    # and heading levels are what the book made them.
    assert ('<h3 id="titulo-3">LV</h3><h3>Olhos de ressaca</h3>'
            '<form class="mark-here"') in page
    assert not re.search(r"<h[1-6][^>]*>[^<]*<form", page)
    assert re.findall(r'<li class="lvl-[0-9]"><a href="#(titulo-[0-9]+)">',
                      page) == ["titulo-1", "titulo-2",
                                "titulo-3", "titulo-4"]
    assert "“Marcar aqui”, embaixo de um capítulo" in page
    assert "<script" not in page
    # The kept showing is the book alone: no token, no button, no
    # renderer bump owed for a control assembled per page.
    showing, entries, _total = reader._epub_body(
        reader.node.get_work(record.work_id), record.work_id)
    assert "mark-here" not in showing and len(entries) == 4


def test_mark_here_over_http_saves_that_exact_chapter():
    node = Node(name="mark-here-1112-http")
    record = node.add_work(
        BARE, Identity.generate(), title="Livro Nu",
        author="Ana Autora", format="epub", license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        conn = http.client.HTTPConnection(
            base.split("://", 1)[1], timeout=10)
        conn.request("GET", f"/read/{record.work_id}?open=1")
        page = conn.getresponse().read().decode()
        form = [f for f in mark_forms(page) if f[2] == "titulo-3"][0]
        body = urllib.parse.urlencode(
            {"token": form[1], "chapter": form[2]})
        conn.request("POST", form[0], body=body, headers={
            "Content-Type": "application/x-www-form-urlencoded"})
        response = conn.getresponse()
        response.read()
        assert response.status == 303
        assert response.getheader("Location") == (
            f"/read/{record.work_id}?to=continuar#continuar")
        # Landing back: that chapter says it is saved instead of
        # offering the button again; the others still offer theirs.
        conn.request("GET", f"/read/{record.work_id}?to=continuar&open=1")
        landed = conn.getresponse().read().decode()
        assert '<span id="continuar"></span><h3 id="titulo-3">' in landed
        assert ("Você parou aqui — o seu marcador está salvo neste "
                "capítulo, só nesta máquina.") in landed
        assert [f[2] for f in mark_forms(landed)] == [
            "titulo-1", "titulo-2", "titulo-4"]
        conn.request("GET", "/shelf")
        assert "Você parou em: LV — Olhos de ressaca" in (
            conn.getresponse().read().decode())
    finally:
        server.shutdown()


def test_mark_here_keeps_the_note_and_works_across_parts(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 700)
    filler = "".join(f"<p>Paragrafo {n} " + "palavra " * 12 + ".</p>"
                     for n in range(12))
    long_book = make_book([("c1", "livro.xhtml", chapter(
        "Livro",
        "<p>Abre o livro.</p>"
        f"<h4>I</h4><h4>Comeco</h4>{filler}"
        f"<h4>II</h4><h4>Meio</h4>{filler}"
        f"<h4>III</h4><h4>Fim longe</h4>{filler}"))])
    reader, record = shelf(long_book, "Livro Longo")
    reader.reading.set(record.work_id, "reading", 5, "minha nota")
    first = reader.read_page(record.work_id, part=1).decode()
    last_part = reader.read_part_for_anchor(record.work_id, "titulo-3")
    assert last_part and last_part > 1
    last = reader.read_page(record.work_id, part=last_part).decode()
    # Each part carries the controls of the chapters it really
    # shows, no button for a chapter that is not on the page.
    assert "titulo-3" not in [f[2] for f in mark_forms(first)]
    assert "titulo-3" in [f[2] for f in mark_forms(last)]
    entry = reader.mark_chapter(record.work_id, "titulo-3")
    assert entry.place == "titulo-3" and entry.note == "minha nota"
    landed = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert "Fim longe" in landed and "Você parou aqui" in landed


def test_a_title_heading_chapter_and_a_book_without_an_index():
    # An ordinary book: the anchor is the empty span before the
    # printed title, and the control stands under that title.
    ordinary = make_book([
        (f"c{n}", f"{n}.xhtml", chapter(
            name, f"<h1>{name}</h1><p>Texto {n}.</p>"))
        for n, name in enumerate(
            ("Primeiro", "Segundo", "Terceiro", "Quarto"), 1)])
    reader, record = shelf(ordinary, "Livro Comum")
    page = reader.read_page(record.work_id).decode()
    assert len(mark_forms(page)) == 4
    assert ('<span id="titulo-2"></span><h2 id="chapter-1">Segundo'
            '</h2><form class="mark-here"') in page
    # No index, no invented chapters, no buttons.
    plain = make_book([("c1", "livro.xhtml", chapter(
        "Livro", "<p>So texto, sem titulo nenhum.</p>"
                 "<p>Mais texto.</p>"))])
    reader, record = shelf(plain, "Sem Indice")
    assert 'class="mark-here"' not in reader.read_page(
        record.work_id).decode()


def test_mark_here_in_english(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "en")
    reader, record = shelf(BARE)
    page = reader.read_page(record.work_id).decode()
    assert ">Mark here</button>" in page
    assert "Marcar aqui" not in page
