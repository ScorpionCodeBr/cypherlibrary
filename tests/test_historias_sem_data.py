"""Historias sem Data enters the shelf: eighteen stories from
Machado de Assis's maturity (1884) in the 1884 B. L. Garnier
edition, the year of the original publication, period spelling.
Honest label: the printed errata is kept as issued and the errors
it lists were not corrected here, nor transcription slips; the
source copy's page markers stay in the text. Exact source EPUB."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "2520939c677fb93bf8bf274187affc16f951d35aac7213488d2190f7bcec2b2c"


def test_historias_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == "Histórias sem Data")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Machado de Assis", 1908, 1884, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "Histórias sem Data")
    assert (source.sha256, source.size, source.format) == (SHA, 208478, "epub")
    assert source.year == 1884
    assert "1884 B. L. Garnier" in source.edition
    assert "printed errata" in source.edition
    assert "not corrected here" in source.edition
    data = (ROOT / "site/books/historias-sem-data.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 208478


def test_historias_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "edição de 1884, ortografia da época" in html
    assert (html.index(">Helena<") < html.index(">Histórias sem Data<")
            < html.index(">Iaiá Garcia<"))
    read = (ROOT / "site/read/historias-sem-data.html").read_text(encoding="utf-8")
    assert "errata impressa" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    assert "B. L. GARNIER" in book
    assert "Escaparam alguns erros typographicos" in book
    assert "teve a idéa de fundar uma egreja" in book
    assert "sobrescriptada ao nosso consul em Changai" in book
    assert "FIM DAS ACADEMIAS DE SIÃO." in book
    assert (book.index("<h2>ADVERTENCIA</h2>")
            < book.index("<h2>A EGREJA DO DIABO</h2>")
            < book.index("<h2>CAPITULO DOS CHAPÉOS</h2>")
            < book.index("<h2>AS ACADEMIAS DE SIÃO</h2>"))
    assert book.count("<h2>") == 19  # advertencia + 18 contos do indice
    assert book.count("<h3>") == 27
    assert "<img" not in book
    works = json.loads((ROOT / "site/classics.json").read_text(encoding="utf-8"))["works"]
    assert any(w["title"] == "Histórias sem Data" and w["sha256"] == SHA for w in works)


def test_historias_is_bundled_offline():
    from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == "Histórias sem Data")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
