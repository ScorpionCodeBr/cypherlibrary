"""Marilia de Dirceo enters the shelf: the Lisbon copy whose
first two parts are dated 1824 and third 1812, proved on its
own title pages (the source catalog gives no original
publication). Honest label: 1824 is this copy's year, never a
first edition; the third part's attribution is the 1812
edition's and authenticity of every poem in it is not asserted;
transcription marks stay visible; printed closes kept, none
invented. Exact source EPUB, the cache copy the pin names.
Site page/card and the re-signed channel catalog are the
integrator's final site, not asserted here."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = ("02c37e86c08b76b4c4ff54b96b39e88847999480fb971f2f14746"
       "b5b463d9ec2")
LYRA1 = ("Eu, Marilia, não sou algum vaqueiro,\n"
         "Que viva de guardar alheio gado,\n"
         "De tosco trato, de expressões grosseiro,")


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


def test_marilia_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS
                 if e.title == "Marilia de Dirceo")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Tomás António Gonzaga", 1810, 1824, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "Marilia de Dirceo")
    assert (source.sha256, source.size, source.format) == (
        SHA, 138701, "epub")
    assert source.url.endswith("/pg18082.epub")
    for honest in ("not a first edition", "1812",
                   "POR F.A.G.", "not asserted",
                   "[~q]", "source-generated cover",
                   "not page by page against a facsimile"):
        assert honest in source.edition, honest
    assert "article 43" in source.license
    assert "no modern edition" in source.license
    data = (ROOT / "site/books/marilia-de-dirceo.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 138701
    assert len(CLASSICS) == 53 and len(CLASSIC_SOURCES) == 58
    pt = [s for s in CLASSIC_SOURCES if s.language == "pt"]
    pt_epub = [s for s in pt if s.format == "epub"]
    assert len(pt) == 46 and len(pt_epub) == 45
    assert sum(s.size for s in pt_epub) == 12_179_918
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))
    assert works["classics"] == 53 and len(works["works"]) == 58
    assert any(w["title"] == "Marilia de Dirceo"
               and w["sha256"] == SHA for w in works["works"])


def test_marilia_reader_verses_parts_and_license_in_place():
    from cypherlibrary import Identity, Node, extract_epub_text
    from cypherlibrary.reader import Reader
    data = (ROOT / "site/books/marilia-de-dirceo.epub").read_bytes()
    result = extract_epub_text(data)
    paras = [str(p) for c in result.chapters for p in c.paragraphs]
    # <br> verses: a stanza is one block, a verse a line.
    assert any(p.startswith(LYRA1) for p in paras)
    assert not any("vaqueiro, Que viva" in p for p in paras)
    assert any("Graças, Marilia bella,\nGraças á minha Estrella!"
               in p for p in paras)
    joined = "\n".join(paras)
    for printed in ("PRIMEIRA PARTE.", "SEGUNDA PARTE.",
                    "TERCEIRA PARTE.", "AO LEITOR.",
                    "FIM DA 1.^a PARTE.", "Na Impressão Regia. Anno 1812."):
        assert printed in joined, printed
    node = Node(name="marilia")
    record = node.add_work(
        data, Identity.generate(), title="Marilia de Dirceo",
        author="Tomás António Gonzaga", format="epub",
        license="Public domain")
    # The book reads in parts: the checks below run over the
    # whole book, part by part in order, concatenated.
    reader = Reader(node)
    page = "".join(all_pages(reader, record.work_id))
    assert LYRA1 in page and "white-space:pre-line" in page
    # Source license only after the book's final printed FIM.
    end = page.rindex("Douto me instrue")
    assert all(m.start() > end
               for m in re.finditer("FULL LICENSE", page))


def test_marilia_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS
                 if e[0] == "Marilia de Dirceo")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
