"""Amor de Salvação enters the shelf: Camilo's declared
counterpoint of Amor de Perdição, in the Porto edition of 1864,
in his lifetime. Honest label: the title page states no edition
number, so 1864 is this edition's year, never a first-edition
claim; period spelling kept; the dedication and the OBSERVAÇÃO
the author's own, Byron and Hugo on the title page, Garrett and
Castilho quoted inside -- and that enumeration is by directed
sweeps plus sampling, not a line-by-line reading, declared
wherever the copy is described rather than hidden. The printed
FIM stands in the source chunk whose title is the license's; it
must still read before the license, never after it. Exact source
EPUB, the cache copy the pin names. The re-signed channel
catalog is the integrator's step (the curation key lives outside
the repository), not asserted here."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = ("f6f7e9e4f7407823c95a9184328a9542db39103fdb78d10d5cf915"
       "87135e7a76")
CHAPTERS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII",
            "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI",
            "XVII", "XVIII", "XIX", "XX", "XXI", "XXII", "XXIII"]


def _read_whole(reader, work_id):
    """Every reading part, in order: a long book now reads in
    parts of at most 60,000 characters, so the whole book is
    the parts concatenated, discovered by following each
    part's ?parte=<next> navigation link to the end."""
    parts = []
    number = 1
    while True:
        chunk = reader.read_page(work_id, part=number).decode()
        parts.append(chunk)
        if f"?parte={number + 1}" not in chunk:
            break
        number += 1
    assert len(parts) > 1  # this book is long: more than one part
    return "".join(parts)


def test_amor_de_salvacao_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS
                 if e.title == "Amor de Salvação")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Camilo Castelo Branco", 1890, 1864, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "Amor de Salvação")
    assert (source.sha256, source.size, source.format) == (
        SHA, 208850, "epub")
    assert source.url.endswith("/pg26988.epub")
    for honest in ("no edition number", "not a first edition",
                   "humilimamente", "OBSERVAÇÃO",
                   "Byron", "Victor Hugo", "Garrett", "Castilho",
                   "not a line-by-line reading",
                   "source-generated cover",
                   "not page by page against a facsimile"):
        assert honest in source.edition, honest
    assert "article 41" in source.license
    assert "not a line-by-line reading" in source.license
    assert "no modern edition" in source.license
    data = (ROOT / "site/books/amor-de-salvacao.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 208850
    assert len(CLASSICS) == 53 and len(CLASSIC_SOURCES) == 58
    pt = [s for s in CLASSIC_SOURCES if s.language == "pt"]
    pt_epub = [s for s in pt if s.format == "epub"]
    assert len(pt) == 46 and len(pt_epub) == 45
    assert sum(s.size for s in pt_epub) == 12_179_918
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))
    assert works["classics"] == 53 and len(works["works"]) == 58
    assert any(w["title"] == "Amor de Salvação"
               and w["sha256"] == SHA for w in works["works"])


def test_amor_de_salvacao_opens_whole_in_the_reader():
    from cypherlibrary import Identity, Node, extract_epub_text
    from cypherlibrary.reader import Reader
    data = (ROOT / "site/books/amor-de-salvacao.epub").read_bytes()
    result = extract_epub_text(data)
    paras = [str(p) for c in result.chapters for p in c.paragraphs]
    joined = "\n".join(paras)
    # Beginning, middle and end, in the edition's own spelling.
    assert "Estava claro o céo, tepido o ar" in joined
    assert "significação de horror" in joined
    assert "Não sou eu sosinha a felicitar meu primo" in joined
    # Every chapter heading the copy carries, in order (some
    # stand as chunk titles, the rest as paragraphs).
    seen = []
    for chapter in result.chapters:
        inside = [str(p).strip() for p in chapter.paragraphs
                  if str(p).strip() in CHAPTERS]
        # Two chunk titles repeat the chapter they open (XI,
        # XV); count each printed heading once.
        if (chapter.title in CHAPTERS + ["CONCLUSÃO"]
                and chapter.title not in inside):
            seen.append(chapter.title)
        seen += inside
    assert seen == CHAPTERS + ["CONCLUSÃO"]
    node = Node(name="salvacao")
    record = node.add_work(
        data, Identity.generate(), title="Amor de Salvação",
        author="Camilo Castelo Branco", format="epub",
        license="Public domain")
    page = _read_whole(Reader(node), record.work_id)
    assert "Estava claro o céo" in page
    assert "Não sou eu sosinha" in page
    # The printed FIM lives in the license-titled chunk; it
    # still reads before the license text, never after it.
    fim = page.index(">FIM<")
    assert page.index("Não sou eu sosinha") < fim
    assert all(m.start() > fim
               for m in re.finditer("FULL LICENSE", page))


def test_amor_de_salvacao_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "o rosto não diz número de edição" in html
    assert (html.index(">Amor de Perdição<")
            < html.index(">Amor de Salvação<")
            < html.index(">Cantos<"))
    read = (ROOT / "site/read/amor-de-salvacao.html").read_text(
        encoding="utf-8")
    assert "nenhuma primeira edição é afirmada" in read
    assert "não de leitura linha a linha" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    headings = re.findall(r"<h2[^>]*>([^<]+)</h2>", book)
    assert headings == (["A JOSÉ GOMES MONTEIRO", "OBSERVAÇÃO",
                         "AMOR DE SALVAÇÃO"]
                        + CHAPTERS + ["CONCLUSÃO"])
    assert "Estava claro o céo, tepido o ar" in book
    assert "significação de horror" in book
    assert book.rstrip().endswith('<p class="centro">FIM</p>')
    assert "FULL LICENSE" not in book


def test_amor_de_salvacao_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS
                 if e[0] == "Amor de Salvação")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
