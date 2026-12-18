"""Helena enters the shelf: Machado de Assis's 1876 romantic-phase
novel, one verified public-domain work in the site, the bundled
starter shelf and the signed catalog declarations. The label stays
honest: first edition, original spelling, but the source copy has
no transcription notes and at least one probable transcription
slip in chapter I, kept exactly as in the copy and declared, never
silently corrected. The EPUB is the exact source copy; the reading
page keeps all 28 chapters in spine order and the printed index,
with the title page as text, out of the chapter index."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "b6265299a1d2c7de9186f4a3867509307cc06b4e0bc7d96a28d29512993fda6b"


def test_helena_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == "Helena")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Machado de Assis", 1908, 1876, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "Helena")
    assert (source.sha256, source.size, source.format) == (
        SHA, 214606, "epub")
    assert "1876" in source.edition
    # The transcription caveat, said out loud, never hidden.
    assert "probable transcription slip" in source.edition
    assert "never silently corrected" in source.edition
    data = (ROOT / "site/books/helena.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 214606


def test_helena_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "primeira edição de 1876, ortografia original" in html
    assert (html.index(">Hamlet<")
            < html.index(">Helena<")
            < html.index(">Iracema<"))
    read = (ROOT / "site/read/helena.html").read_text(encoding="utf-8")
    assert "Machado de Assis" in read
    assert "provável erro de transcrição" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    # The whole novel, in spine order, original spelling intact,
    # the probable slip preserved exactly as in the copy.
    assert "O conselheiro Vale morreu" in book
    assert "acompanharam o fim do até a morada ultima" in book
    assert "terceiro beijo de seu pae" in book
    assert "BIBLIOTHECA UNIVERSAL" in book
    assert "B.L. GARNIER" in book
    assert (book.index("<h3>CAPITULO I</h3>")
            < book.index("<h3>CAPITULO XIV</h3>")
            < book.index("<h3>CAPITULO XXVIII</h3>")
            < book.index("<h3>FIM</h3>"))
    assert book.count("<h2>") == 1  # the printed INDICE
    assert book.count("<h3>") == 29  # I..XXVIII + FIM, nothing else
    heads = re.findall(r"<h[23]>(.*?)</h[23]>", book)
    # The mixed-heading title page never pollutes the chapter index.
    assert not any(h in ("HELENA", "POR", "1876", "MACHADO DE ASSIS",
                         "BIBLIOTHECA UNIVERSAL") for h in heads)
    assert "<img" not in book  # the source figcenter is empty
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == "Helena"
               and w["sha256"] == SHA for w in works)


def test_helena_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == "Helena")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
