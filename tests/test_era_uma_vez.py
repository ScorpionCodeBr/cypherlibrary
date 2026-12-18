"""Era uma vez... enters the shelf: the first Portuguese
children's book here, one verified public-domain work in the
site, the bundled starter shelf and the signed catalog
declarations, with the 1917 spelling said out loud. The EPUB is
the exact source copy; the tale has no chapters, so the reading
page is running text with no index, declared on the page."""

import hashlib
import json
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "5284d2c831a2c1411fe4411d5184d6be24e88550ff44e95bfb4eeb8d116f9ece"


def test_era_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == "Era uma vez...")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Júlia Lopes de Almeida", 1934, 1917, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "Era uma vez...")
    assert (source.sha256, source.size, source.format) == (
        SHA, 79506, "epub")
    assert "1917" in source.edition
    assert "original spelling" in source.edition
    assert "Filinto de Almeida" in source.edition
    data = (ROOT / "site/books/era-uma-vez.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 79506


def test_era_on_site_with_original_spelling_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "edição de 1917, ortografia original" in html
    assert (html.index(">Don Quijote de la Mancha<")
            < html.index(">Era uma vez...<")
            < html.index(">Frankenstein; or, The Modern Prometheus<"))
    read = (ROOT / "site/read/era-uma-vez.html").read_text(
        encoding="utf-8")
    assert "Júlia Lopes de Almeida" in read
    assert "ortografia original" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    # The whole tale, 1917 spelling intact, no invented chapters.
    assert "Princesa Edeltrudes nasceu" in book
    assert "o peor cego é o que não quer vêr" in book
    assert "82, RUA SÃO JOSÉ, 82" in book
    assert "sem índice" in read
    assert read.count("<h2>") == 1 and "<h3>" not in book
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == "Era uma vez..."
               and w["sha256"] == SHA for w in works)


def test_era_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS
                 if e[0] == "Era uma vez...")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
