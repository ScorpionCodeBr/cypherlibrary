"""Como e porque sou romancista enters the shelf: Alencar's
literary autobiography in letter form, not a novel, in the Rio
de Janeiro edition of 1893. Honest label: the title page states
no edition number, so 1893 is this edition's year, never a
first-edition claim; the letter is dated and signed May 1873,
its final sentence left interrupted as the edition's own note
declares; the presentation is his son Mário's (died 1925);
period spelling and observed transcription slips kept exactly;
the guillemet quotations enumerated by directed sweeps plus
sampling, not a line-by-line reading, declared wherever the
copy is described. The edition's three footnotes stand in the
source chunk whose title is the license's; they must still
read with the book, before the license. Exact source EPUB, the
cache copy the pin names. The re-signed channel catalog is the
integrator's step (the curation key lives outside the
repository), not asserted here."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = ("bdea5ed796db87b91445963d149105c7be18cc6996b593582d4b94"
       "e696a65703")
CHAPTERS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]


def test_como_e_porque_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS
                 if e.title == "Como e porque sou romancista")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "José de Alencar", 1877, 1893, "pt")
    assert "not a novel" in entry.curation_note
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title
                  == "Como e porque sou romancista")
    assert (source.sha256, source.size, source.format) == (
        SHA, 103218, "epub")
    assert source.url.endswith("/pg29040.epub")
    for honest in ("no edition number", "not a first edition",
                   "not a novel", "left interrupted",
                   "Mário de Alencar", "trimphante",
                   "tom a rota asperrima", "Mendes Leal",
                   "not a line-by-line reading",
                   "source-generated cover",
                   "not page by page against a facsimile"):
        assert honest in source.edition, honest
    assert "article 41" in source.license
    assert "article 43" in source.license
    assert "not a line-by-line reading" in source.license
    assert "no modern edition" in source.license
    data = (ROOT / "site/books/como-e-porque-sou-romancista.epub"
            ).read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 103218
    assert len(CLASSICS) == 52 and len(CLASSIC_SOURCES) == 57
    pt = [s for s in CLASSIC_SOURCES if s.language == "pt"]
    pt_epub = [s for s in pt if s.format == "epub"]
    assert len(pt) == 45 and len(pt_epub) == 44
    assert sum(s.size for s in pt_epub) == 11_848_991
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))
    assert works["classics"] == 52 and len(works["works"]) == 57
    assert any(w["title"] == "Como e porque sou romancista"
               and w["sha256"] == SHA for w in works["works"])
    # 51 until the integrator re-signs the catalog with the
    # curation key, which lives outside the repository.
    acervo = json.loads((ROOT / "site/acervo.json").read_text(
        encoding="utf-8"))
    assert len(acervo["books"]) == 51


def test_como_e_porque_opens_whole_in_the_reader():
    from cypherlibrary import Identity, Node, extract_epub_text
    from cypherlibrary.reader import Reader
    data = (ROOT / "site/books/como-e-porque-sou-romancista.epub"
            ).read_bytes()
    result = extract_epub_text(data)
    paras = [str(p) for c in result.chapters for p in c.paragraphs]
    joined = "\n".join(paras)
    # Beginning, middle and end, in the edition's own spelling,
    # the declared slips kept exactly.
    assert "autobiographia litteraria" in joined
    assert "Na conversa que tivemos, ha dias" in joined
    assert "amigo e collega de anno em S. Paulo" in joined
    assert "genio trimphante que sobe ao Pantheon" in joined
    assert "tom a rota asperrima" in joined
    assert "Excedi-me além do que devia; o prazer da conversa" \
        in joined
    assert "Maio de 1873." in joined
    seen = [p.strip() for p in paras if p.strip() in CHAPTERS]
    assert seen == CHAPTERS
    node = Node(name="romancista")
    record = node.add_work(
        data, Identity.generate(),
        title="Como e porque sou romancista",
        author="José de Alencar", format="epub",
        license="Public domain")
    page = Reader(node).read_page(record.work_id).decode()
    assert "Na conversa que tivemos" in page
    assert "Maio de 1873" in page
    # The three footnotes live in the license-titled chunk; they
    # still read after the signature and before the license.
    note = page.index("interrompida a phrase final")
    assert page.index("Maio de 1873") < note
    assert all(m.start() > note
               for m in re.finditer("FULL LICENSE", page))


def test_como_e_porque_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "a autobiografia literária de Alencar, não um romance" \
        in html
    assert (html.index(">Cinco minutos<")
            < html.index(">Como e porque sou romancista<")
            < html.index(">Contos<"))
    read = (ROOT / "site/read/como-e-porque-sou-romancista.html"
            ).read_text(encoding="utf-8")
    assert "nenhuma primeira edição é afirmada" in read
    assert "não de leitura linha a linha" in read
    assert "gralhas de transcrição observadas e mantidas" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    headings = re.findall(r"<h2[^>]*>([^<]+)</h2>", book)
    assert headings == CHAPTERS
    assert "Na conversa que tivemos, ha dias" in book
    assert "amigo e collega de anno em S. Paulo" in book
    assert "genio trimphante que sobe ao Pantheon" in book
    assert "tom a rota asperrima" in book
    assert "<p>Maio de 1873.</p>" in book
    assert book.count('<p class="nota">') == 3
    assert "Aqui ficou interrompida a phrase final" in book
    assert "FULL LICENSE" not in book
    assert "{55}" not in book  # page markers are not the text


def test_como_e_porque_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS
                 if e[0] == "Como e porque sou romancista")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
