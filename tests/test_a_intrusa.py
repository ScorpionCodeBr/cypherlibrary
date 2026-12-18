"""A Intrusa enters the shelf: Júlia Lopes de Almeida's 1908
novel, one verified public-domain work in the site, the bundled
starter shelf and the signed catalog declarations, with the 1908
spelling said out loud. The EPUB is the exact source copy; the
reading page keeps all 21 chapters and the printed index."""

import hashlib
import json
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "4a3e72e6e89a9c6bf13155dc75822e557fda11d59303c74f0c99b55de974aaea"


def test_intrusa_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == "A Intrusa")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Júlia Lopes de Almeida", 1934, 1908, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "A Intrusa")
    assert (source.sha256, source.size, source.format) == (
        SHA, 323037, "epub")
    assert "1908" in source.edition
    assert "original spelling" in source.edition
    assert "1905" in source.edition  # the newspaper serial, said
    data = (ROOT / "site/books/a-intrusa.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 323037


def test_intrusa_on_site_with_original_spelling_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "edição de 1908, ortografia original" in html
    assert (html.index(">A Falência<")
            < html.index(">A Intrusa<")
            < html.index(">A Pata da Gazela<"))
    read = (ROOT / "site/read/a-intrusa.html").read_text(
        encoding="utf-8")
    assert "Júlia Lopes de Almeida" in read
    assert "ortografia original" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    # The whole novel, 1908 spelling intact, real chapters.
    assert "—Que temporal!" in book
    assert "—Meu filho!" in book
    assert "LIVRARIA FRANCISCO ALVES" in book
    assert book.count("<h2>") == 1  # the printed INDICE
    assert book.count("<h3>") == 22  # I..XXI + FIM
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == "A Intrusa"
               and w["sha256"] == SHA for w in works)


def test_intrusa_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == "A Intrusa")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
