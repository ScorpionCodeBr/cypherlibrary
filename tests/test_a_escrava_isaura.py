"""A Escrava Isaura enters the shelf: Bernardo Guimarães's 1875
abolitionist novel, one verified public-domain work in the site, the
bundled starter shelf and the signed catalog declarations. The label
stays honest: spelling of the period, but the source transcription
declares corrections in its own notes, so this is never sold as a
letter-for-letter reproduction of the print. The EPUB is the exact
source copy; the reading page keeps all 22 chapters in spine order,
the printed index and those transcription notes."""

import hashlib
import json
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "c25d379521577093bd3ec9957a0a97491b50fb7c397595587449b682f9decdf4"


def test_isaura_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == "A Escrava Isaura")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Bernardo Guimarães", 1884, 1875, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "A Escrava Isaura")
    assert (source.sha256, source.size, source.format) == (
        SHA, 280373, "epub")
    assert "1875" in source.edition
    # The transcription caveat, said out loud, never hidden.
    assert "not a letter-for-letter" in source.edition
    assert "original spelling" not in source.edition
    data = (ROOT / "site/books/a-escrava-isaura.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 280373


def test_isaura_on_site_with_honest_spelling_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "primeira edição de 1875, ortografia da época" in html
    assert (html.index(">A Cidade e as Serras<")
            < html.index(">A Escrava Isaura<")
            < html.index(">A Falência<"))
    read = (ROOT / "site/read/a-escrava-isaura.html").read_text(
        encoding="utf-8")
    assert "Bernardo Guimarães" in read
    assert "correções declaradas" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    # The whole novel, in spine order (lexicographic chunks would
    # start at chapter VIII), period spelling intact.
    assert "Era nos primeiros annos" in book
    assert "Desd’o berço respirando" in book  # Isaura's song, in verse
    assert "rebentado o craneo" in book
    assert "B. L. GARNIER" in book
    assert (book.index("<h3>CAPITULO I.</h3>")
            < book.index("<h3>Capitulo VIII.</h3>")
            < book.index("<h3>Capitulo XXII.</h3>"))
    assert book.count("<h2>") == 1  # the printed INDICE
    # I..XXII + FIM + the transcription notes, kept visible.
    assert book.count("<h3>") == 24
    assert "NOTAS DE TRANSCRIÇÃO" in book
    assert "<img" not in book  # the source figcenter is empty
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == "A Escrava Isaura"
               and w["sha256"] == SHA for w in works)


def test_isaura_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS
                 if e[0] == "A Escrava Isaura")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
