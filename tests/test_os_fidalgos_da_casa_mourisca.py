"""Os Fidalgos da Casa Mourisca enters the shelf: Júlio Dinis's
rural novel, both volumes of the Porto printing of 1871. Honest
label: the title pages state no edition number, so never a
first-edition claim, and 1871 is the year of the author's death
with no month stated, so neither lifetime nor posthumous is
claimed from the copy; no preface, apparatus or printed index,
two quoted verses of Victor Hugo (died 1885) and one credited
phrase of Almeida Garrett (died 1854), the enumeration by
indented blocks and quotation sweeps declared wherever the copy
is described; period spelling and observed transcription slips
kept exactly, the body numbering XV a second time and skipping
the label XXV kept and never renumbered. The book's license
reads in Portuguese on the record, not English only. Exact
source EPUB, the cache copy the pin names. The re-signed channel
catalog is the integrator's step (the curation key lives outside
the repository), not asserted here."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = ("17834c8038a90539725e9d01989f922be264a6155d37e3285e7286329a"
       "e88e46")
TITLE = "Os Fidalgos da Casa Mourisca"
SLUG = "os-fidalgos-da-casa-mourisca"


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


def test_fidalgos_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == TITLE)
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Júlio Dinis", 1871, 1871, "pt")
    assert "no first-edition claim" in entry.curation_note
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == TITLE)
    assert (source.sha256, source.size, source.format) == (
        SHA, 459362, "epub")
    assert source.url.endswith("/pg16428.epub")
    assert len(source.edition) <= 2000  # the fetch list's cap
    for honest in ("both volumes", "no edition number",
                   "no first-edition claim", "states no month",
                   "CHRONICA", "Victor Hugo (died 1885)",
                   "Almeida Garrett (died 1854)",
                   "not a line-by-line reading",
                   "XV a second time", "skips the label XXV",
                   "never renumbered", "source-generated cover",
                   "37 numbered chapters",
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
    assert "Garrett" in pt_license
    data = (ROOT / f"site/books/{SLUG}.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 459362
    assert len(CLASSICS) == 53 and len(CLASSIC_SOURCES) == 58
    pt = [s for s in CLASSIC_SOURCES if s.language == "pt"]
    pt_epub = [s for s in pt if s.format == "epub"]
    assert len(pt) == 46 and len(pt_epub) == 45
    assert sum(s.size for s in pt_epub) == 12_179_918
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))
    assert works["classics"] == 53 and len(works["works"]) == 58
    assert any(w["title"] == TITLE and w["sha256"] == SHA
               and w["year"] == 1871 for w in works["works"])
    # 51 until the integrator re-signs the catalog with the
    # curation key, which lives outside the repository.
    acervo = json.loads((ROOT / "site/acervo.json").read_text(
        encoding="utf-8"))
    assert len(acervo["books"]) == 51


def test_fidalgos_opens_whole_in_the_reader():
    from cypherlibrary import Identity, Node, extract_epub_text
    from cypherlibrary.display import DisplaySettings
    from cypherlibrary.reader import Reader
    data = (ROOT / f"site/books/{SLUG}.epub").read_bytes()
    result = extract_epub_text(data)
    joined = "\n".join(str(p) for c in result.chapters
                       for p in c.paragraphs)
    # Beginning, the volume break, the second XV and the end,
    # in the edition's own spelling.
    assert "A tradição popular em Portugal" in joined
    assert "FIM DO PRIMEIRO VOLUME" in joined
    assert "Emquanto frei Januario" in joined
    assert ("Ao outro dia pela manhã, estava Mauricio"
            in joined)
    assert "Não se fez esperar muito o casamento" in joined
    assert "tradição pupular" in joined
    node = Node(name="fidalgos")
    record = node.add_work(
        data, Identity.generate(), title=TITLE,
        author="Júlio Dinis", format="epub",
        language="pt", license="Public domain")
    settings = DisplaySettings()
    settings.language = "pt-BR"
    reader = Reader(node, display=settings)
    page = _read_whole(reader, record.work_id)
    for part in ("CONCLUSÃO", "tradição pupular"):
        assert part in page, part
    closing = page.index("tradição pupular")
    assert all(m.start() > closing
               for m in re.finditer("FULL LICENSE", page))
    found = reader.read_page(record.work_id,
                             find="Mourisca").decode()
    assert "neste livro" in found


def test_fidalgos_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "os Negrões de Villar de Corvos" in html
    assert (html.index(">O Primo Basílio<")
            < html.index(f">{TITLE}<")
            < html.index(">Os Maias<"))
    read = (ROOT / f"site/read/{SLUG}.html").read_text(
        encoding="utf-8")
    assert "nenhuma primeira edição é afirmada" in read
    assert "não de leitura linha a linha" in read
    assert "gralhas de transcrição observadas e mantidas" in read
    assert "XV vem numerado duas vezes" in read
    assert "Licença, em português" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    headings = re.findall(r"<h2[^>]*>([^<]+)</h2>", book)
    # The duplicated XV and the skipped XXV, kept as found.
    assert headings.count("XV") == 2
    assert "XXV" not in headings
    assert "XXXVII" in headings and "CONCLUSÃO" in headings
    assert "<h3>FIM</h3>" in book
    assert "tradição pupular" in book
    assert "FULL LICENSE" not in book


def test_fidalgos_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == TITLE)
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
