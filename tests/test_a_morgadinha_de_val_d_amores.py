"""A Morgadinha de Val-D'Amores / Entre a Flauta e a Viola
enters the shelf: Camilo's comic theatre, two plays in one
volume, not a novel, in the Porto edition of 1871. Honest
label: the title page states no edition number, so 1871 is
this edition's year, never a first-edition claim; the author's
own ADVERTENCIA and his signed 1871 performance-rights notice
kept exactly; the composer named in the preface (Sá Noronha,
died 1881) did not collaborate and no music is in the copy;
the folk verses and the Minho village auto are anonymous
tradition by the author's own declaration, with no
verse-by-verse proof claimed, declared wherever the copy is
described; period spelling and observed transcription slips
kept exactly, and the farce's SCENA X to XII numbering jump
kept as found. The book's license reads in Portuguese on the
record, not English only. Exact source EPUB, the cache copy
the pin names. The re-signed channel catalog is the
integrator's step (the curation key lives outside the
repository), not asserted here."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = ("cc297e687a3d0053ee87e19b06f39b5c86e9cd1851eb747c300224b"
       "329466e5b")
TITLE = ("A Morgadinha de Val-D'Amores / Entre a Flauta e a "
         "Viola")
SLUG = "a-morgadinha-de-val-d-amores-entre-a-flauta-e-a-viola"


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


def test_morgadinha_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == TITLE)
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Camilo Castelo Branco", 1890, 1871, "pt")
    assert "two plays" in entry.curation_note
    assert "not a novel" in entry.curation_note
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == TITLE)
    assert (source.sha256, source.size, source.format) == (
        SHA, 134508, "epub")
    assert source.url.endswith("/pg30461.epub")
    for honest in ("no edition number", "not a first edition",
                   "not a novel", "ADVERTENCIA", "Sá Noronha",
                   "no music or score", "popular songs",
                   "no verse-by-verse proof",
                   "not a line-by-line reading", "Vigor Hugo",
                   "rewolver", "cicumstantes",
                   "jumps from SCENA X to SCENA XII",
                   "never renumbered", "source-generated cover",
                   "not page by page against a facsimile"):
        assert honest in source.edition, honest
    assert "article 41" in source.license
    assert "article 43" in source.license
    assert "no verse-by-verse proof" in source.license
    assert "no modern edition" in source.license
    # The record's license in Portuguese, limits included --
    # a custom license must not reach the reader English only.
    from cypherlibrary.i18n import known_license
    pt_license = known_license("pt-BR", source.license)
    assert pt_license.startswith("Domínio público, peça por peça")
    assert "trova a trova" in pt_license
    assert "art. 41" in pt_license and "art. 43" in pt_license
    assert "Sá Noronha" in pt_license
    data = (ROOT / f"site/books/{SLUG}.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 134508
    assert len(CLASSICS) == 52 and len(CLASSIC_SOURCES) == 57
    pt = [s for s in CLASSIC_SOURCES if s.language == "pt"]
    pt_epub = [s for s in pt if s.format == "epub"]
    assert len(pt) == 45 and len(pt_epub) == 44
    assert sum(s.size for s in pt_epub) == 11_848_991
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))
    assert works["classics"] == 52 and len(works["works"]) == 57
    assert any(w["title"] == TITLE and w["sha256"] == SHA
               for w in works["works"])
    # 51 until the integrator re-signs the catalog with the
    # curation key, which lives outside the repository.
    acervo = json.loads((ROOT / "site/acervo.json").read_text(
        encoding="utf-8"))
    assert len(acervo["books"]) == 51


def test_morgadinha_opens_whole_in_the_reader():
    from cypherlibrary import Identity, Node, extract_epub_text
    from cypherlibrary.display import DisplaySettings
    from cypherlibrary.reader import Reader
    data = (ROOT / f"site/books/{SLUG}.epub").read_bytes()
    result = extract_epub_text(data)
    paras = [str(p) for c in result.chapters for p in c.paragraphs]
    joined = "\n".join(paras)
    # Beginning, middle and end, in the edition's own spelling,
    # the declared slips kept exactly.
    assert "feitos ou copiados" in joined  # the ADVERTENCIA
    assert "FIGURAS DO AUTO DOS TRES REIS MAGOS" in joined
    assert "tem o seu Vigor Hugo" in joined
    assert "rewolver" in joined
    assert "Sombra de Nino" in joined
    assert "Os direitos de representação das duas comedias" \
        in joined
    assert "3 de Fevereiro de 1871" in joined
    node = Node(name="morgadinha")
    record = node.add_work(
        data, Identity.generate(), title=TITLE,
        author="Camilo Castelo Branco", format="epub",
        language="pt", license="Public domain")
    settings = DisplaySettings()
    settings.language = "pt-BR"
    reader = Reader(node, display=settings)
    page = _read_whole(reader, record.work_id)
    for part in ("ADVERTENCIA", "ACTO PRIMEIRO", "ACTO SEGUNDO",
                 "ACTO TERCEIRO", "SCENA ULTIMA", "ACTO UNICO",
                 "SCENA XII"):
        assert part in page, part
    # Both printed endings, and the signed 1871 notice reads
    # with the book, before the source license.
    assert page.count("FIM.") >= 2
    notice = page.index("Os direitos de representação")
    assert all(m.start() > notice
               for m in re.finditer("FULL LICENSE", page))
    # Searching inside the book finds a known word, counted.
    found = reader.read_page(record.work_id,
                             find="rewolver").decode()
    assert "1 ocorrência neste livro" in found


def test_morgadinha_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "o teatro cômico de Camilo, duas peças, não um romance" \
        in html
    assert (html.index(">A Intrusa<")
            < html.index(f">{TITLE}<")
            < html.index(">A Pata da Gazela<"))
    read = (ROOT / f"site/read/{SLUG}.html").read_text(
        encoding="utf-8")
    assert "nenhuma primeira edição é afirmada" in read
    assert "sem prova trova a trova" in read
    assert "não de leitura linha a linha" in read
    assert "gralhas de transcrição observadas e mantidas" in read
    assert "Licença, em português" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    headings = re.findall(r"<h2[^>]*>([^<]+)</h2>", book)
    assert headings[0] == "ADVERTENCIA"
    for part in ("ACTO PRIMEIRO", "ACTO SEGUNDO",
                 "ACTO TERCEIRO", "SCENA ULTIMA",
                 "ENTRE A FLAUTA E A VIOLA", "ACTO UNICO"):
        assert part in headings, part
    # The farce jumps X to XII, kept as found, never renumbered.
    tail = headings[headings.index("ACTO UNICO"):]
    assert "SCENA XI" not in tail
    assert tail.index("SCENA X") + 1 == tail.index("SCENA XII")
    assert "COMEDIA EM TRÊS ACTOS" in book
    assert "ENTREMEZ EM UM ACTO" in book
    assert "tem o seu Vigor Hugo" in book
    assert book.count(">FIM.<") == 2
    assert "Os direitos de representação das duas comedias" in book
    assert "Porto, 3 de Fevereiro de 1871." in book
    assert '<p class="verso">' in book  # sung verses, line by line
    assert "FULL LICENSE" not in book
    assert not re.search(r"\{[0-9ivx]+\}", book)  # no page markers


def test_morgadinha_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == TITLE)
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
