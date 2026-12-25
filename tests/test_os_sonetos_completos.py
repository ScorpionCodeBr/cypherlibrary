"""Os Sonetos Completos enters the shelf: Antero de Quental's
philosophical sonnets, poetry, not a novel, in the Porto edition
of 1886, in the poet's lifetime. Honest label: the title page
states no edition number, so 1886 is this edition's year, never
a first-edition claim, and 'completos' is that title's own word,
not a promise of sonnets written after it; Oliveira Martins'
signed preface (died 1894), two ancient epigraphs with no
translator named, dedications that are names only, the
enumeration by directed sweeps plus sampling declared wherever
the copy is described; period spelling and observed
transcription slips kept exactly, the closing 'Dorme na não de
Deus' included. The book's license reads in Portuguese on the
record, not English only. Exact source EPUB, the cache copy the
pin names. The re-signed channel catalog is the integrator's
step (the curation key lives outside the repository), not
asserted here."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = ("61d1e5d32760f5369587d4a0e341c4e56947248f8aed1999f89cd117"
       "d1bf622f")
TITLE = "Os Sonetos Completos"
SLUG = "os-sonetos-completos"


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


def test_sonetos_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == TITLE)
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Antero de Quental", 1891, 1886, "pt")
    assert "poetry, not a novel" in entry.curation_note
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == TITLE)
    assert (source.sha256, source.size, source.format) == (
        SHA, 136028, "epub")
    assert source.url.endswith("/pg20142.epub")
    assert len(source.edition) <= 2000  # the fetch list's cap
    for honest in ("no edition number", "not a first edition",
                   "poetry, not a novel", "Oliveira Martins",
                   "died 1894", "109 entries",
                   "the 1886 title's own word",
                   "no translator named",
                   "not a line-by-line reading",
                   "Dorme na não de Deus", "Ardentes filhas",
                   "source-generated cover",
                   "not page by page against a facsimile"):
        assert honest in source.edition, honest
    assert "article 41" in source.license
    assert "since 1962" in source.license
    assert "since 1965" in source.license
    assert "no modern edition" in source.license
    # The record's license in Portuguese, limits included --
    # a custom license must not reach the reader English only.
    from cypherlibrary.i18n import known_license
    pt_license = known_license("pt-BR", source.license)
    assert pt_license.startswith("Domínio público, peça por peça")
    assert "art. 41" in pt_license
    assert "não de leitura linha a linha" in pt_license
    assert "Oliveira Martins" in pt_license
    data = (ROOT / f"site/books/{SLUG}.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 136028
    assert len(CLASSICS) == 53 and len(CLASSIC_SOURCES) == 58
    pt = [s for s in CLASSIC_SOURCES if s.language == "pt"]
    pt_epub = [s for s in pt if s.format == "epub"]
    assert len(pt) == 46 and len(pt_epub) == 45
    assert sum(s.size for s in pt_epub) == 12_179_918
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))
    assert works["classics"] == 53 and len(works["works"]) == 58
    assert any(w["title"] == TITLE and w["sha256"] == SHA
               for w in works["works"])
    # 51 until the integrator re-signs the catalog with the
    # curation key, which lives outside the repository.
    acervo = json.loads((ROOT / "site/acervo.json").read_text(
        encoding="utf-8"))
    assert len(acervo["books"]) == 51


def test_sonetos_opens_whole_in_the_reader():
    from cypherlibrary import Identity, Node, extract_epub_text
    from cypherlibrary.display import DisplaySettings
    from cypherlibrary.reader import Reader
    data = (ROOT / f"site/books/{SLUG}.epub").read_bytes()
    result = extract_epub_text(data)
    paras = [str(p) for c in result.chapters for p in c.paragraphs]
    joined = "\n".join(paras)
    # Beginning, middle and end, in the edition's own spelling,
    # the declared slips kept exactly.
    assert "Escrevendo estas breves paginas" in joined  # preface
    assert "Encostados ás grades da prisão" in joined
    assert "Nenhum de vós ao certo me conhece" in joined  # Homo
    assert "Dixit insipiens in corde suo" in joined
    assert "Morrer é ser iniciado" in joined
    assert "Dorme na não de Deus eternamente" in joined
    assert "[pag. 121]" in joined  # the printed index
    node = Node(name="sonetos")
    record = node.add_work(
        data, Identity.generate(), title=TITLE,
        author="Antero de Quental", format="epub",
        language="pt", license="Public domain")
    settings = DisplaySettings()
    settings.language = "pt-BR"
    reader = Reader(node, display=settings)
    page = _read_whole(reader, record.work_id)
    for part in ("OS CAPTIVOS", "A FADA NEGRA", "HOMO",
                 "Elogio da Morte", "Na mão de Deus", "INDICE"):
        assert part in page, part
    # The closing sonnet and the index read with the book,
    # before the source license.
    closing = page.index("Dorme na não de Deus")
    assert all(m.start() > closing
               for m in re.finditer("FULL LICENSE", page))
    # Searching inside the book finds a known word, counted.
    found = reader.read_page(record.work_id,
                             find="Amaritudo").decode()
    assert "1 ocorrência neste livro" in found


def test_sonetos_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "a poesia filosófica de Antero, não um romance" in html
    assert (html.index(">Os Sertões<")
            < html.index(f">{TITLE}<")
            < html.index(">Papéis Avulsos<"))
    read = (ROOT / f"site/read/{SLUG}.html").read_text(
        encoding="utf-8")
    assert "nenhuma primeira edição é afirmada" in read
    assert "não de leitura linha a linha" in read
    assert "gralhas de transcrição observadas e mantidas" in read
    assert "Licença, em português" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    headings = re.findall(r"<h2[^>]*>([^<]+)</h2>", book)
    assert headings[0] == "OS SONETOS COMPLETOS"
    for part in ("OS CAPTIVOS", "OS VENCIDOS", "ENTRE SOMBRAS",
                 "HYMNO DA MANHÃ", "A FADA NEGRA", "INDICE"):
        assert part in headings, part
    assert "1860—1862" in book and "1880—1884" in book
    assert "Dorme na não de Deus eternamente" in book
    assert '<p class="verso">' in book  # verse, line by line
    assert "FULL LICENSE" not in book


def test_sonetos_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == TITLE)
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
