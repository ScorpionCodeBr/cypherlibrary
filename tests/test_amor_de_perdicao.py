"""Amor de Perdição enters the shelf: one verified
public-domain work, in the site, the bundled starter shelf and
the signed catalog declarations, with the 1862 spelling and the
source transcription's marks said out loud. The EPUB is the
exact source copy; only the site reading page tidies the
transcription marks, and it declares that on the page itself."""

import hashlib
import json
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "a7aacc7332296867b8263b0fdb0d2c2ba48730719b164ff0b78a85921d2a19c3"


def test_amor_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS
                 if e.title == "Amor de Perdição")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Camilo Castelo Branco", 1890, 1862, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "Amor de Perdição")
    assert (source.sha256, source.size, source.format) == (
        SHA, 201115, "epub")
    assert "first edition" in source.edition
    assert "1862" in source.edition
    assert "plain-text marks" in source.edition
    data = (ROOT / "site/books/amor-de-perdicao.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 201115


def test_amor_on_site_with_original_spelling_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "edição original de 1862, ortografia original" in html
    assert (html.index(">Adventures of Huckleberry Finn<")
            < html.index(">Amor de Perdição<")
            < html.index(">Cinco minutos<"))
    read = (ROOT / "site/read/amor-de-perdicao.html").read_text(
        encoding="utf-8")
    assert "Camilo Castelo Branco" in read
    assert "ortografia original" in read
    assert "Fonte e direitos" in read
    # Declared reading-page cleanup: no caret marks in the book,
    # and the page says what was tidied; the 1862 spelling stays.
    book = read.split('<details class="fonte">')[0]
    assert "^" not in book
    assert "marcas da transcrição" in read
    assert "jámais" in book
    # A real chapter index: two parts, twenty chapters, including
    # the second part's III (present in the EPUB, dropped by the
    # text extractor when it opens a file).
    assert read.count("<h3>") == 20
    assert "SEGUNDA PARTE." in read
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == "Amor de Perdição"
               and w["sha256"] == SHA for w in works)


def test_amor_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS
                 if e[0] == "Amor de Perdição")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
