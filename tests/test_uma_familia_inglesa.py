"""Uma Família Inglesa enters the shelf: Júlio Dinis's Porto
novel, the third edition, Porto, 1875, four years after the
author's death. Honest label: not a printing he revised, never a
first-edition claim, the card's title in today's spelling where
the copy's own is INGLEZA; no preface or apparatus, the songs and
the Breton legend in the author's own Portuguese versions
(Mackay died 1889, Morris 1864, Féval 1887), a few short
fragments unattributed, the enumeration by verse blocks and
quotation sweeps declared wherever the copy is described; period
spelling and observed transcription slips kept exactly, and the
body numbering 'Revista da noite' VI a second time, where the
printed index says VII, kept and never renumbered. The book's
license reads in Portuguese on the record, not English only.
Exact source EPUB, the cache copy the pin names. The re-signed
channel catalog is the integrator's step (the curation key lives
outside the repository), not asserted here."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = ("ad809ea02aaf903effd26e665da927328168c326af68c2aa461b4e0e8"
       "e53408d")
TITLE = "Uma Família Inglesa"
SLUG = "uma-familia-inglesa"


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


def test_familia_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == TITLE)
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Júlio Dinis", 1871, 1875, "pt")
    assert "third edition" in entry.curation_note
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == TITLE)
    assert (source.sha256, source.size, source.format) == (
        SHA, 421388, "epub")
    assert source.url.endswith("/pg16443.epub")
    assert len(source.edition) <= 2000  # the fetch list's cap
    for honest in ("third edition", "not a printing he revised",
                   "never a first-edition claim", "INGLEZA",
                   "Mackay died 1889", "Morris 1864",
                   "Féval 1887", "remain unattributed",
                   "not a line-by-line reading",
                   "VI a second time", "never renumbered",
                   "source-generated cover",
                   "39 titled chapters",
                   "not page by page against a facsimile"):
        assert honest in source.edition, honest
    assert "article 41" in source.license
    assert "since 1942" in source.license
    assert "no modern edition" in source.license
    from cypherlibrary.i18n import known_license
    pt_license = known_license("pt-BR", source.license)
    assert pt_license.startswith("Domínio público, peça por peça")
    assert "art. 41" in pt_license
    assert "não de leitura linha a linha" in pt_license
    assert "Féval" in pt_license
    data = (ROOT / f"site/books/{SLUG}.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 421388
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


def test_familia_opens_whole_in_the_reader():
    from cypherlibrary import Identity, Node, extract_epub_text
    from cypherlibrary.display import DisplaySettings
    from cypherlibrary.reader import Reader
    data = (ROOT / f"site/books/{SLUG}.epub").read_bytes()
    result = extract_epub_text(data)
    paras = [str(p) for c in result.chapters for p in c.paragraphs]
    joined = "\n".join(paras)
    # Beginning, middle and end, in the edition's own spelling.
    assert "Entre os subditos da rainha Victoria" in joined
    assert "Que se chamava Amel, com a mulher Pennor" in joined
    assert "Jenny é sempre o anjo bom da familia" in joined
    assert "[1] Paul Feval." in joined
    assert "VII" in joined and "Revista da noite" in joined
    node = Node(name="familia")
    record = node.add_work(
        data, Identity.generate(), title=TITLE,
        author="Júlio Dinis", format="epub",
        language="pt", license="Public domain")
    settings = DisplaySettings()
    settings.language = "pt-BR"
    reader = Reader(node, display=settings)
    page = _read_whole(reader, record.work_id)
    for part in ("ESPECIE DE PROLOGO", "REVISTA DA NOITE",
                 "CONCLUSÃO", "INDICE"):
        assert part in page, part
    closing = page.index("Jenny é sempre o anjo bom")
    assert all(m.start() > closing
               for m in re.finditer("FULL LICENSE", page))
    found = reader.read_page(record.work_id,
                             find="Pennor").decode()
    assert "neste livro" in found


def test_familia_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "uma casa inglesa no Porto da Guerra da Crimeia" in html
    assert (html.index(">Ubirajara<")
            < html.index(f">{TITLE}<")
            < html.index(">War and Peace<"))
    read = (ROOT / f"site/read/{SLUG}.html").read_text(
        encoding="utf-8")
    assert "nenhuma primeira edição é afirmada" in read
    assert "não de leitura linha a linha" in read
    assert "gralhas de transcrição observadas e mantidas" in read
    assert "numerado VI outra vez" in read
    assert "Licença, em português" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    headings = re.findall(r"<h2[^>]*>([^<]+)</h2>", book)
    assert headings[0] == "UMA FAMILIA INGLEZA"
    # The duplicated VI, kept as found; the index closes it.
    assert headings.count("VI") == 2
    assert "CONCLUSÃO" in headings and "INDICE" in headings
    assert "Jenny é sempre o anjo bom da familia" in book
    assert "FULL LICENSE" not in book


def test_familia_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == TITLE)
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
