"""A Ilustre Casa de Ramires enters the shelf: Eca de Queiros's
semi-posthumous novel (1900) in the 1900 Chardron / Lello & Irmao
edition, period spelling. Honest label: the serial ran unfinished
in 1897-1899, the book came out shortly after the author's death
and its own printed note says the proof revision from page 417 on
was not his; the source copy is old HTML with no marked
paragraphs, separated on the site page by the copy's own double
breaks without touching a word; transcription slips kept exactly;
the title page's ornament did not come as an image. Exact source
EPUB."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "787d5ff380a66aa6b47e891b76cd9b3a1be33c2ed2cdb3fe1110b317c73d9120"
TITLE = "A Ilustre Casa de Ramires"


def test_ramires_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == TITLE)
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Eça de Queirós", 1900, 1900, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == TITLE)
    assert (source.sha256, source.size, source.format) == (SHA, 384807, "epub")
    assert source.year == 1900
    assert "1900 Livraria Chardron" in source.edition
    assert "semi-posthumous" in source.edition
    assert "page 417" in source.edition
    assert "no marked paragraphs" in source.edition
    assert "kept exactly" in source.edition
    data = (ROOT / "site/books/a-ilustre-casa-de-ramires.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 384807


def test_ramires_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "edição de 1900, ortografia da época" in html
    assert (html.index(">A Falência<")
            < html.index(">A Ilustre Casa de Ramires<")
            < html.index(">A Intrusa<"))
    read = (ROOT / "site/read/a-ilustre-casa-de-ramires.html").read_text(
        encoding="utf-8")
    assert "não marca parágrafos" in read
    assert "semipóstumo" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    assert "LIVRARIA CHARDRON" in book
    assert "A Illustre Casa de Ramires" in book  # o rosto, como impresso
    assert "Obras do mesmo auctor" in book
    assert "Desde as quatro horas da tarde" in book
    assert "—Portugal." in book
    assert "desde paginas 417" in book  # a nota impressa da edicao
    assert "THE FULL PROJECT GUTENBERG" not in book
    assert re.findall(r"<h2>(.*?)</h2>", book) == [
        "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX",
        "X", "XI", "XII", "FIM"]
    assert book.count("<p>") > 2000  # paragrafos reais, nao um muro
    assert "<img" not in book
    works = json.loads((ROOT / "site/classics.json").read_text(encoding="utf-8"))["works"]
    assert any(w["title"] == TITLE and w["sha256"] == SHA for w in works)


def test_ramires_is_bundled_offline():
    from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == TITLE)
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
