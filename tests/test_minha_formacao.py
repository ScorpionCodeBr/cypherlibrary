"""Minha Formação enters the shelf: Joaquim Nabuco's intellectual
autobiography, the Rio de Janeiro and Paris printing of 1900.
Honest label: the title page and period cover state no edition
number, so never a first-edition claim; preface, dedication and
the four footnotes are the author's own, no illustrator or
modern apparatus; the identified quoted third parties all died
by 1923 (the long passages by 1898), one anonymous English
review article of 1890, one Tacitus passage in the translation
the copy itself credits, with the translator's dates not
reverified -- every limit declared wherever the copy is
described; period spelling and observed transcription slips
kept exactly, chapter headings differing slightly from the
printed index kept as found. The book's license reads in
Portuguese on the record, not English only. Exact source EPUB,
the cache copy the pin names. The re-signed channel catalog is
the integrator's step (the curation key lives outside the
repository), not asserted here."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = ("c95491633249a5cdf4632dcfe5de0441906de7204b4aaf8f07238825"
       "c2cfb1c4")
TITLE = "Minha Formação"
SLUG = "minha-formacao"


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


def test_minha_formacao_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == TITLE)
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Joaquim Nabuco", 1910, 1900, "pt")
    assert "no first-edition claim" in entry.curation_note
    assert "a memoir, not a novel" in entry.curation_note
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == TITLE)
    assert (source.sha256, source.size, source.format) == (
        SHA, 330927, "epub")
    assert source.url.endswith("/pg76030.epub")
    assert len(source.edition) <= 2000  # the fetch list's cap
    for honest in ("Rio de Janeiro and Paris printing of 1900",
                   "no first-edition claim",
                   "8 April 1900",
                   "dead by 1923",
                   "anonymous English review article of 1890",
                   "Tacitus",
                   "not a line-by-line reading",
                   "cannot be dated person by person",
                   "un mestre", "BRAZILEIRA", "BRASILEIRA",
                   "26 numbered chapters",
                   "not page by page against a facsimile"):
        assert honest in source.edition, honest
    assert "article 41" in source.license
    assert "since 1981" in source.license
    assert "article 43" in source.license
    assert "no modern edition" in source.license
    from cypherlibrary.i18n import known_license
    pt_license = known_license("pt-BR", source.license)
    assert pt_license.startswith("Domínio público, peça por peça")
    assert "art. 41" in pt_license
    assert "art. 43" in pt_license
    assert "não de leitura linha a linha" in pt_license
    assert "Tácito" in pt_license
    data = (ROOT / f"site/books/{SLUG}.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 330927
    assert len(CLASSICS) == 53 and len(CLASSIC_SOURCES) == 58
    pt = [s for s in CLASSIC_SOURCES if s.language == "pt"]
    pt_epub = [s for s in pt if s.format == "epub"]
    assert len(pt) == 46 and len(pt_epub) == 45
    assert sum(s.size for s in pt_epub) == 12_179_918
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))
    assert works["classics"] == 53 and len(works["works"]) == 58
    assert any(w["title"] == TITLE and w["sha256"] == SHA
               and w["year"] == 1900 for w in works["works"])
    # 51 until the integrator re-signs the catalog with the
    # curation key, which lives outside the repository.
    acervo = json.loads((ROOT / "site/acervo.json").read_text(
        encoding="utf-8"))
    assert len(acervo["books"]) == 51


def test_minha_formacao_opens_whole_in_the_reader():
    from cypherlibrary import Identity, Node, extract_epub_text
    from cypherlibrary.display import DisplaySettings
    from cypherlibrary.reader import Reader
    data = (ROOT / f"site/books/{SLUG}.epub").read_bytes()
    result = extract_epub_text(data)
    joined = "\n".join(str(p) for c in result.chapters
                       for p in c.paragraphs)
    # Beginning, middle and end, in the edition's own spelling.
    assert "Não preciso remontar ao collegio" in joined
    assert "Massangana" in joined
    assert "vidros de Epicteto" in joined
    node = Node(name="nabuco")
    record = node.add_work(
        data, Identity.generate(), title=TITLE,
        author="Joaquim Nabuco", format="epub",
        language="pt", license="Public domain")
    settings = DisplaySettings()
    settings.language = "pt-BR"
    reader = Reader(node, display=settings)
    page = _read_whole(reader, record.work_id)
    for part in ("MASSANGANA", "vidros de Epicteto", "FIM"):
        assert part in page, part
    closing = page.index("vidros de Epicteto")
    assert all(m.start() > closing
               for m in re.finditer("FULL LICENSE", page))
    found = reader.read_page(record.work_id,
                             find="Massangana").decode()
    assert "neste livro" in found


def test_minha_formacao_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "a autobiografia do abolicionista" in html
    assert (html.index(">Memórias Póstumas de Brás Cubas<")
            < html.index(f">{TITLE}<")
            < html.index(">Mistério do Natal<"))
    read = (ROOT / f"site/read/{SLUG}.html").read_text(
        encoding="utf-8")
    assert "nenhuma primeira edição é afirmada" in read
    assert "não de leitura linha a linha" in read
    assert "gralhas de transcrição observadas e mantidas" in read
    assert "Licença, em português" in read
    assert "MASSANGANA" in read
    assert "vidros de Epicteto" in read
