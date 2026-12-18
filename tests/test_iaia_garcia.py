"""Iaiá Garcia enters the shelf: Machado de Assis's last
romantic-phase novel (1878), one verified public-domain work in
the site, the bundled starter shelf and the signed catalog
declarations. The label stays honest: the copy is NOT the first
edition but the posthumous 1919 "nova edição" (Livraria Garnier),
which spells the title "Yayá Garcia" -- shelved under today's
"Iaiá Garcia" so readers find it, with the 1919 spelling declared
on the book page and kept exactly in the text. The EPUB is the
exact source copy; the reading page keeps all 17 numeral-only
chapters in spine order, the printed index and FIN, with the
title page as text, out of the chapter index."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "e0d483e3e64cbe715e842898428b5c629d4a2ea5b94df003db6f6e55375c2a52"


def test_iaia_garcia_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == "Iaiá Garcia")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Machado de Assis", 1908, 1878, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "Iaiá Garcia")
    assert (source.sha256, source.size, source.format) == (
        SHA, 290271, "epub")
    # Work year on the card, edition said out loud (the Iracema /
    # Os Sertões house pattern): never "first edition".
    assert source.year == 1878
    assert "1919" in source.edition
    assert "not the first edition" in source.edition
    assert "Yayá Garcia" in source.edition
    data = (ROOT / "site/books/iaia-garcia.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 290271


def test_iaia_garcia_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "edição de 1919, ortografia da época" in html
    assert (html.index(">Helena<")
            < html.index(">Iaiá Garcia<")
            < html.index(">Iracema<"))
    read = (ROOT / "site/read/iaia-garcia.html").read_text(
        encoding="utf-8")
    assert "Machado de Assis" in read
    assert "não é a primeira edição" in read
    assert "Yayá Garcia" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    # The whole novel, in spine order, period spelling intact.
    assert "Luiz Garcia transpunha a soleira da porta" in book
    assert "Alguma cousa escapa ao naufragio das illusões" in book
    assert "NOVA EDIÇÃO" in book
    assert "LIVRARIA GARNIER" in book
    assert (book.index("<h3>I</h3>")
            < book.index("<h3>IX</h3>")
            < book.index("<h3>XVII</h3>")
            < book.index("<h3>FIN</h3>"))
    assert book.count("<h2>") == 1  # the printed INDICE
    assert book.count("<h3>") == 18  # I..XVII + FIN, nothing else
    heads = re.findall(r"<h[23]>(.*?)</h[23]>", book)
    assert not any("YAYÁ" in h or "1919" in h or "GARNIER" in h
                   or "CAPITULO" in h for h in heads)
    assert "<img" not in book
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == "Iaiá Garcia"
               and w["sha256"] == SHA for w in works)


def test_iaia_garcia_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS
                 if e[0] == "Iaiá Garcia")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
