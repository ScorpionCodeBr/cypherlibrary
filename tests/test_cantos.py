"""Cantos enters the shelf: the third edition, Leipzig,
1860, in the author's lifetime, the gathered poetry of
Goncalves Dias. Honest label: 1860 is this edition's year,
never a first edition or a first gathering (the gathering's
prologue is 1857, its first year not in the copy), period
spelling with the source transcription's declared
consistency, repeated headings kept repeated, no printed
FIM invented, completeness by printed index, pagination and
close. This book also showed a real reader failure: a poem
set as div.verse lines inside div.stanza read as one glued
wall of a paragraph, because the XML path read a container
with no block descendant inline. A block container is a
block now, and a container holding only lines is one block
of tight lines -- a verse per line, the stanzas separated,
in the program and on the site page. Exact source EPUB, the
illustrated variant the pin was taken from."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = ("76d884cae9fffc1b3a0f5f939132ce41781c83ee7903ba254a3"
       "caadc396ca7fe")
EXILIO = ("Minha terra tem palmeiras,\nOnde canta o Sabiá;\n"
          "As aves, que aqui gorgeião,\nNão gorgeião como lá.")
YJUCA = ("No meio das tabas de amenos verdores,\n"
         "Cercadas de troncos—cobertos de flores,\n"
         "Alteião-se os tectos d’altiva nação;")


def all_pages(reader, work_id):
    """Every reading part of a long book, in order: the first
    part's navigation names them all (``?parte=<n>`` up to the
    total), and each part is fetched through the reader exactly
    as a person following that navigation would."""
    first = reader.read_page(work_id).decode()
    total = max((int(number) for number in
                 re.findall(r"\?parte=(\d+)", first)), default=1)
    return [first] + [
        reader.read_page(work_id, part=number).decode()
        for number in range(2, total + 1)]


def test_cantos_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == "Cantos")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Antônio Gonçalves Dias", 1864, 1860, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "Cantos")
    assert (source.sha256, source.size, source.format) == (
        SHA, 600437, "epub")
    assert source.url.endswith("/pg74854-images.epub")
    assert "not a first edition and not the first gathering" \
        in source.edition
    assert "Dresden, 30 March 1857" in source.edition
    assert "untouched orthography is not claimed" \
        in source.edition
    assert "no printed FIM, and none invented" in source.edition
    assert "nossas ores" in source.edition
    assert "article 43" in source.license
    assert "not identified name by name" in source.license
    assert "Herculano" in source.license
    data = (ROOT / "site/books/cantos.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 600437
    # The counters this book moves, measured on the lists.
    assert len(CLASSICS) == 52 and len(CLASSIC_SOURCES) == 57
    pt_epub = [s for s in CLASSIC_SOURCES
               if s.language == "pt" and s.format == "epub"]
    assert len(pt_epub) == 44
    assert sum(s.size for s in pt_epub) == 11_848_991
    acervo = json.loads((ROOT / "site/acervo.json").read_text(
        encoding="utf-8"))
    assert any(b["title"] == "Cantos" and b["sha256"] == SHA
               for b in acervo["books"])
    # 51 until the integrator re-signs the catalog with
    # Amor de Salvação, Como e porque sou romancista and
    # A Morgadinha de Val-D'Amores (the curation key is
    # outside the repo); that re-sign makes it 55 and this pin moves with it.
    assert len(acervo["books"]) == 51


def test_a_poem_of_div_lines_is_never_a_wall():
    # The regression this book forced, on a small book of the
    # same shape: stanza divs of verse divs, a textless page
    # anchor between lines, prose around them. Before the fix
    # the whole poem was one glued paragraph.
    from cypherlibrary import extract_epub_text
    from tests.test_epub_text import chapter, make_book
    book = extract_epub_text(make_book([("c1", "cap1.xhtml",
        chapter("Poema",
            "<p>antes</p>"
            '<div class="poetry-container"><div class="poetry">'
            '<div class="stanza">'
            '<div class="verse indent0">verso um,</div>'
            '<div class="verse indent0">verso dois.</div>'
            '<span id="Page_4"></span></div>'
            '<div class="stanza">'
            '<div class="verse indent0">outra estrofe,</div>'
            '<div class="verse indent2">verso final.</div>'
            "</div></div></div>"
            "<p>depois</p>"
            # Richer containers keep the ordinary walk: loose
            # words and a paragraph are not lines.
            "<div>solto<p>paragrafo</p></div>"))]))
    paras = [str(p) for c in book.chapters for p in c.paragraphs]
    assert "verso um,\nverso dois." in paras
    assert "outra estrofe,\nverso final." in paras
    assert not any("verso um, verso dois" in p for p in paras)
    assert paras.index("antes") < paras.index(
        "verso um,\nverso dois.") < paras.index("depois")
    assert "paragrafo" in paras


def test_cantos_on_site_with_honest_label_and_verses():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "1860 é o ano desta edição, não primeira edição" in html
    assert (html.index(">Amor de Perdição<")
            < html.index(">Cantos<")
            < html.index(">Cinco minutos<"))
    read = (ROOT / "site/read/cantos.html").read_text(
        encoding="utf-8")
    assert "não é primeira edição nem a primeira reunião" in read
    assert "limpeza mínima, declarada aqui" in read
    assert "nenhum foi inventado" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    # Every verse its own line, every stanza its own block:
    # the copy's 12,600 verses, none glued to the next.
    assert book.count('<span class="v"') == 12_600
    assert ('<p class="verso"><span class="v">Minha terra tem '
            'palmeiras,</span><span class="v">Onde canta o '
            'Sabiá;</span>') in book
    assert "palmeiras, Onde canta" not in book
    assert "No meio das tabas de amenos verdores,</span>" in book
    assert "Meninos, eu vi!" in book
    assert "COIMBRA" in book and "Julho 1843" in book
    # Headings as printed, repeats included, no page marker
    # or license title ever a heading or loose in the book.
    heads = [re.sub(r"\s+", " ",
                    re.sub(r"<[^>]+>", " ", t)).strip()
             for _, t in re.findall(r"<(h2|h3)[^>]*>(.*?)</\1>",
                                    book, re.S)]
    for repeated in ("PRIMEIROS CANTOS.", "POESIAS AMERICANAS.",
                     "POESIAS DIVERSAS.", "HYMNOS."):
        assert heads.count(repeated) == 2, repeated
    assert "TABYRA." in heads
    assert "TABYRA. (POESIA AMERICANA.)" in heads
    assert "IV. ——" in heads
    assert not any("[Pg" in h or "LICENSE" in h for h in heads)
    assert "LICENSE" not in book and "[Pg" not in book
    assert "<h2>FIM</h2>" not in book
    # The printed index still clicks: its page numbers point
    # at the empty page anchors, and no internal link dangles.
    ids = set(re.findall(r'id="([^"]+)"', read))
    hrefs = re.findall(r'href="#([^"]+)"', book)
    assert hrefs and all(h in ids for h in hrefs)
    assert len(re.findall(r'href="#Footnote_', book)) == 4
    assert len(re.findall(r'href="#FNanchor_', book)) == 4
    # Title page, portrait and vignette, the edition's own.
    for name in ("rosto-1860", "retrato", "vinheta-1860"):
        assert (ROOT / f"site/read/cantos/{name}.jpg").is_file()
        assert f"cantos/{name}.jpg" in book
    assert book.index("Impresso em Leipzig") \
        < book.index("NOTAS DE TRANSCRIÇÃO.")
    assert "nossas ores" in book
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == "Cantos" and w["sha256"] == SHA
               for w in works)


def test_cantos_reader_verses_index_and_license_in_place():
    from cypherlibrary import Identity, Node, extract_epub_text
    from cypherlibrary.reader import Reader
    data = (ROOT / "site/books/cantos.epub").read_bytes()
    result = extract_epub_text(data)
    paras = [str(p) for c in result.chapters for p in c.paragraphs]
    # A stanza is one block, a verse a line -- measured on
    # the two poems a reader opens first.
    assert EXILIO in paras
    assert any(p.startswith(YJUCA) for p in paras)
    assert not any("palmeiras, Onde canta" in p for p in paras)
    node = Node(name="cantos")
    record = node.add_work(
        data, Identity.generate(), title="Cantos",
        author="Antônio Gonçalves Dias", format="epub",
        license="Public domain")
    # The book reads in parts: the checks below run over the
    # whole book, part by part in order, concatenated.
    reader = Reader(node)
    page = "".join(all_pages(reader, record.work_id))
    assert EXILIO in page  # pre-line block, lines intact
    assert "white-space:pre-line" in page
    start = page.index('<details class="book-index">')
    index = page[start:page.index("</details>", start)]
    # An index entry in another part is a ``?parte=<n>`` link to
    # the same anchor, not a plain fragment; both name the entry.
    labels = [re.sub(r"<[^>]+>", "", inner).strip()
              for _, inner in re.findall(
                  r'<li class="lvl-[0-9]"><a href="'
                  r'(?:[^"]*\?parte=[0-9]+)?#(titulo-[0-9]+)">'
                  r"(.*?)</a>", index, re.S)]
    # Repeated sections qualified, never deduplicated; no
    # page marker ever a chapter.
    for qualified in ("PRIMEIROS CANTOS. (1 ", "PRIMEIROS CANTOS. (2 ",
                      "HYMNOS. (2 "):
        assert any(label.startswith(qualified) for label in labels)
    assert "TABYRA. (POESIA AMERICANA.)" in labels
    assert "III. Y-JUCA-PYRAMA." in labels
    assert not any("[Pg" in label for label in labels)
    # The last file's license never lands mid-book: every
    # LICENSE stands after the Leipzig colophon.
    colophon = page.index("Impresso em Leipzig")
    assert all(m.start() > colophon
               for m in re.finditer("LICENSE", page))
    assert page.count("<img") >= 3


def test_cantos_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == "Cantos")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
