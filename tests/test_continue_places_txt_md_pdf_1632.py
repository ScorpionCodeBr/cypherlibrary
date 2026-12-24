"""Continue really continues in the books a person brings.

Reproduced by rigorous hidden clients on the exact published
0.29.0 (2026-12-18 16:32): in her own 243 KB TXT, "Continuar de
onde você parou" at 50% and at 90% landed at the top, before the
first line, with no warning; a Markdown work with headings was
the same -- zero chapters, zero "Marcar aqui", although its
headings stood on the page. A one-page book had no chapter index
and no part, so the progress strip itself carried the anchor.
The PDF was not tested that cycle and was the same: its pages
stood there, none of them a place.

Now every long TXT, MD, and PDF carries reading places -- the
work's own headings or pages, a place at a paragraph start
through a long stretch without one, about a few pages apart,
bounded however enormous or hostile the book. "Marcar aqui"
saves the exact place through the one progress route (percent
recomputed from the verified book, note kept, local only), and
progress saved before places existed lands at the last place at
or before the typed percent, said as the approximation it is --
never an exact place that was never kept, and never the top in
silence. The book's words do not move: a text's stretches join
back character for character, and a short work keeps its old
page.
"""

import html
import http.client
import re
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary import reader as reader_module
from cypherlibrary.reader import Reader

from test_long_book_parts_0411 import _pdf


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def shelf(data, fmt="txt", title="Livro Dela", path=None):
    node = Node(name="places-1632", path=path)
    record = node.add_work(
        data, Identity.generate(), title=title, author="Ana Autora",
        format=fmt, license="Public domain")
    return Reader(node), record


def long_text(paragraphs=400, hostile=""):
    return "\n\n".join(
        f"PARAGRAFO{number:03d} {hostile}"
        + "A historia segue pela cidade antiga, com gente e ruas "
          "e cartas guardadas. " * 8
        for number in range(1, paragraphs + 1)) + "\n"


def landed_paragraph(page):
    """The paragraph the continuar anchor really stands on."""
    after = page[page.index('id="continuar"'):]
    return int(re.search(r"PARAGRAFO(\d+)", after).group(1))


def mark_forms(page):
    return re.findall(
        r'<form class="mark-here" action="([^"]+)" method="post">'
        r'<input type="hidden" name="token" value="([^"]+)">'
        r'<input type="hidden" name="chapter" value="([^"]+)">',
        page)


def test_a_typed_percent_in_her_own_txt_is_never_the_top():
    text = long_text()
    assert 200_000 < len(text) < 300_000  # the measured book's size
    reader, record = shelf(text.encode())
    # Progress from before places existed: a percent, a note, and
    # no place at all -- the exact state the clients measured.
    for percent, low, high in ((50, 185, 205), (90, 345, 365)):
        reader.reading.set(record.work_id, "reading", percent,
                           "minha nota")
        page = reader.read_page(
            record.work_id, destination="continuar").decode()
        assert low <= landed_paragraph(page) <= high, percent
        assert page.index('id="continuar"') > len(page) * 0.35
        # Honest about what a percent is: approximate, by name,
        # with the exact way offered -- never a kept place faked.
        assert "Continuar de onde você parou (aproximado):" in page
        assert "Nenhum lugar exato foi guardado com esse progresso" \
            in page
        assert "minha nota" in page
    # A percent before the first place says the beginning is the
    # approximation, instead of promising the top was the stop.
    reader.reading.set(record.work_id, "reading", 2, "")
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    # Paginated reading (60,000-char parts): a percent before the
    # first place now lands in the first part, and the strip says
    # that part is the approximation -- no part was saved with
    # this progress, so the beginning is never promised as the
    # exact stop, exactly as the old beginning wording said.
    assert "Continuar de onde você parou (aproximado): parte 1 de 5" \
        in page
    assert "Nenhuma parte foi guardada com esse progresso" in page
    # The places are also a choice by name, in plain Portuguese,
    # and what they are is said -- not chapters the file lacks.
    assert "Marcar onde você parou" in page
    assert "Lugar onde você parou" in page
    assert "não tem capítulos próprios" in page
    assert "do livro · “PARAGRAFO" in page


def test_the_text_is_identical_and_the_hostile_stays_escaped():
    text = long_text(120, hostile="<script>alert(1632)</script> ")
    reader, record = shelf(
        text.encode(), title='<script>alert(9)</script> "Livro"')
    reader.reading.set(record.work_id, "reading", 50, "<img onerror=x>")
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    # Character for character: the stretches join back to the
    # file. The book is read in parts now (60,000 chars each), so
    # the stretches are gathered part by part, in book order,
    # through the reader's own part links.
    first = reader.read_page(record.work_id, part=1).decode()
    total = int(re.search(r"Parte 1 de (\d+)", first).group(1))
    part_pages = [reader.read_page(
        record.work_id, part=number).decode()
        for number in range(1, total + 1)]
    stretches = [piece for part_page in part_pages for piece in
                 re.findall(r"<pre[^>]*>(.*?)</pre>", part_page,
                            re.DOTALL)]
    assert len(stretches) > 5
    assert "".join(html.unescape(piece) for piece in stretches) == text
    # The book's words, its title, the note, and a place's own
    # snippet label are words, never markup -- on the page the
    # reader lands on and on every part of the book.
    assert "<script>alert" not in page and "<img onerror" not in page
    assert "&lt;script&gt;alert(1632)" in page
    for part_page in part_pages:
        assert "<script>alert" not in part_page
        assert "<img onerror" not in part_page
    # A search counts the same words the plain text always had.
    found = reader.read_page(record.work_id, find="cartas").decode()
    assert "960 ocorrências neste livro" in found
    assert 'id="trecho-1"' in found


def test_mark_here_over_http_and_the_place_survives_reopening(tmp_path):
    path = tmp_path / "shelf"
    reader, record = shelf(long_text().encode(), path=path)
    reader.reading.set(record.work_id, "reading", 10, "nota dela")
    server, base = serve_reader_in_thread(reader.node)
    try:
        conn = http.client.HTTPConnection(
            base.split("://", 1)[1], timeout=15)
        conn.request("GET", f"/read/{record.work_id}?open=1")
        page = conn.getresponse().read().decode()
        # The book is read in parts now (60,000 chars each): the
        # mark-here buttons live one part at a time, so walk the
        # parts over HTTP, in book order, and take the middle
        # button of the whole book, as the single page once did.
        total = int(re.search(r"Parte 1 de (\d+)", page).group(1))
        forms = mark_forms(page)
        for part in range(2, total + 1):
            conn.request(
                "GET", f"/read/{record.work_id}?parte={part}")
            forms += mark_forms(conn.getresponse().read().decode())
        assert len(forms) > 20
        action, token, anchor = forms[len(forms) // 2]
        body = urllib.parse.urlencode({"token": token,
                                       "chapter": anchor})
        conn.request("POST", action, body=body, headers={
            "Content-Type": "application/x-www-form-urlencoded"})
        response = conn.getresponse()
        response.read()
        assert response.status == 303
        assert response.getheader("Location") == (
            f"/read/{record.work_id}?to=continuar#continuar")
    finally:
        server.shutdown()
    # Closed and reopened from the disk: the same exact place the
    # click saved, the note intact, the button there saying it is
    # already saved.
    again = Reader(Node(name="places-1632", path=path))
    entry = again.reading.get(record.work_id)
    assert entry.place == anchor and entry.note == "nota dela"
    assert 40 < entry.percent < 65 and "do livro" in entry.place_label
    page = again.read_page(
        record.work_id, destination="continuar").decode()
    assert "Você parou aqui — o seu marcador está salvo neste lugar" \
        in page
    assert f'id="{anchor}"' in page
    assert "(aproximado)" not in page.split("Seu progresso", 1)[1] \
        .split("</p>", 1)[0]
    assert "nota dela" in page
    assert anchor not in [form[2] for form in mark_forms(page)]
    # The card names the place too, and editing only the note
    # keeps it exact, exactly as a chapter is kept.
    assert "Você parou em:" in again.home().decode()
    saved = again.save_progress(record.work_id, "reading",
                                str(entry.percent), "nota nova")
    assert saved.place == anchor and saved.note == "nota nova"
    # A place this book does not carry refuses, changing nothing.
    for bogus in ("ponto-9999", '"><script>', "page-3"):
        with pytest.raises(ValueError):
            again.mark_chapter(record.work_id, bogus)
    assert again.reading.get(record.work_id).place == anchor


def markdown_book():
    book = "# O Livro\n\n"
    for number in range(1, 13):
        book += f"## Capitulo {number} da historia\n\n" + "\n\n".join(
            f"Texto do capitulo {number} paragrafo {piece}. "
            + "Palavras que correm pela pagina sem parar nunca. " * 6
            for piece in range(30)) + "\n\n"
    return book


def test_markdown_headings_are_places_and_long_stretches_gain_one():
    reader, record = shelf(markdown_book().encode(), fmt="md",
                           title="MD Dela")
    page = reader.read_page(record.work_id).decode()
    anchors = [form[2] for form in mark_forms(page)]
    assert "md-capitulo-7-da-historia" in anchors
    assert any(anchor.startswith("ponto-") for anchor in anchors)
    assert "os títulos da própria obra" in page
    # The heading itself, exact, with the percent from the book.
    entry = reader.mark_chapter(
        record.work_id, "md-capitulo-7-da-historia")
    assert entry.place_label == "Capitulo 7 da historia"
    assert 40 < entry.percent < 60
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    landed = page[page.index('id="continuar"'):]
    assert landed.index("Capitulo 7 da historia") < 300
    assert "Você parou aqui" in landed[:900]
    # Old progress at 90% lands deep in the book, never the top.
    reader.reading.set(record.work_id, "reading", 90, "")
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert page.index('id="continuar"') > len(page) * 0.7
    assert "(aproximado)" in page


def test_a_markdown_with_one_heading_still_continues():
    # One title and a whole novel under it: headings alone would
    # land every percent back at the title.
    book = "# So Titulo\n\n" + "\n\n".join(
        f"Paragrafo {number}. "
        + "Texto longo sem titulo nenhum para guiar quem le. " * 8
        for number in range(300))
    reader, record = shelf(book.encode(), fmt="md", title="MD Nu")
    reader.reading.set(record.work_id, "reading", 50, "")
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    # Paginated reading (60,000-char parts): 50% no longer sits
    # mid-page of one whole-book page -- it sits in the middle
    # part, on a paragraph from the middle of the book, never
    # back at the title. The part and the paragraph are the
    # book's own numbers for the same landing.
    shown, total = (int(number) for number in re.search(
        r"Parte (\d+) de (\d+)", page).groups())
    assert (shown, total) == (2, 3)
    after = page[page.index('id="continuar"'):]
    landed = int(re.search(r"Paragrafo (\d+)", after).group(1))
    assert 130 <= landed <= 170
    # The places are spread through the whole book: gathered
    # part by part, there are more than ten of them.
    forms = []
    for part in range(1, total + 1):
        forms += mark_forms(
            reader.read_page(record.work_id, part=part).decode())
    assert len(forms) > 10


def test_a_pdf_continues_at_its_page_and_marks_it_exact():
    pages = [f"Pagina {number} "
             + "palavras da pagina que segue longa " * 60
             for number in range(1, 31)]
    reader, record = shelf(_pdf(pages), fmt="pdf", title="PDF Dela")
    reader.reading.set(record.work_id, "reading", 50, "")
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    landed = page[page.index('id="continuar"'):]
    number = int(re.search(r'id="page-(\d+)"', landed).group(1))
    assert 13 <= number <= 17  # the middle pages, never page one
    assert "(aproximado)" in page
    assert "as páginas do próprio PDF" in page
    entry = reader.mark_chapter(record.work_id, "page-20")
    assert entry.place == "page-20" and entry.place_label == "Página 20"
    assert 55 < entry.percent < 75
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    landed = page[page.index('id="continuar"'):]
    assert landed.index('id="page-20"') < 120
    assert "Você parou aqui" in landed[:700]


def test_a_marked_place_leads_to_its_part_of_a_long_book(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 20_000)
    reader, record = shelf(long_text(200).encode())
    first = reader.read_page(record.work_id, part=1).decode()
    total = int(re.search(r"Parte 1 de (\d+)", first).group(1))
    assert total > 3
    anchors = [anchor for anchor, _label, _at in
               reader_module._text_places(long_text(200), reader.lang)]
    late = anchors[-2]
    reader.mark_chapter(record.work_id, late)
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    shown = int(re.search(r"Parte (\d+) de \d+", page).group(1))
    assert shown > 1 and f'id="{late}"' in page
    assert "Você parou aqui" in page
    # Each part carries only the buttons of the places it shows.
    assert late not in [form[2] for form in mark_forms(first)]


def test_short_works_keep_the_page_they_always_had():
    reader, record = shelf("Um livro curto e inteiro.\n".encode())
    page = reader.read_page(record.work_id).decode()
    assert "<pre>Um livro curto e inteiro.\n</pre>" in page
    assert "mark-here" not in page.split("<article", 1)[1]
    reader, record = shelf(
        "# Curto\n\n## Meio\n\nPoucas palavras.\n".encode(),
        fmt="md", title="MD Curto")
    page = reader.read_page(record.work_id).decode()
    assert 'class="mark-here"' not in page
    assert "Marcar onde você parou" not in page


def test_the_bounds_hold_however_enormous_or_hostile():
    # One unbroken run far past the budget: spaced places, in
    # order, never ten thousand buttons and never a scan a place.
    entries = reader_module._text_places("x" * 12_000_000, "pt-BR")
    assert 0 < len(entries) <= reader_module.MAX_READING_PLACES
    offsets = [offset for _a, _l, offset in entries]
    assert offsets == sorted(set(offsets))
    # Five thousand headings: the deepest go first, the rest are
    # spaced through the whole book, inside the same budget.
    showing = "".join(
        f'<h2 id="md-titulo-{number}">Titulo {number}</h2>'
        f"<p>{'palavra ' * 40}</p>" for number in range(5_000))
    _shown, entries, total = reader_module._html_places(
        showing, "md", "pt-BR")
    assert total > 0
    assert len(entries) <= reader_module.MAX_READING_PLACES
    assert entries[-1][2] > total * 0.9  # spaced, not truncated
    # A scanned PDF's pages are places although its only text is
    # the page headings themselves.
    showing = "".join(
        f'<h2 id="page-{number}">Página {number}</h2>'
        f'<figure><img src="/image/x/{number}"></figure>'
        for number in range(1, 41))
    _shown, entries, _total = reader_module._html_places(
        showing, "pdf", "pt-BR")
    assert [anchor for anchor, _l, _o in entries][:3] == [
        "page-1", "page-2", "page-3"]
    assert len(entries) == 40


def test_the_places_speak_english_too(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "en")
    reader, record = shelf(long_text(60).encode())
    reader.reading.set(record.work_id, "reading", 50, "")
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert "Place where you stopped" in page
    assert ">Mark here</button>" in page
    assert "No exact place was saved with this progress" in page
    assert "Marcar aqui" not in page
