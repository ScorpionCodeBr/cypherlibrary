"""Prosas Barbaras enters the shelf: Eca de Queiros's youthful
feuilletons (1903, posthumous) in the 1903 Chardron / Lello &
Irmao edition, period spelling, with Jayme Batalha Reis's
(1847-1935) introduction, itself public domain in Brazil since
2006. Honest label: the source corrected the printed errata's
problems and punctuation/spelling problems; the frontispiece
did not come as an image; A Morte de Jesus stayed unfinished.
Exact source EPUB."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "adb83ee9da8e25755652f4ccb2263672df13ed11d0707f1152f20fbb140ca4ca"
TITLE = "Prosas Bárbaras"


def test_prosas_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == TITLE)
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Eça de Queirós", 1900, 1903, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == TITLE)
    assert (source.sha256, source.size, source.format) == (SHA, 298541, "epub")
    assert source.year == 1903
    assert "1903 Livraria Chardron" in source.edition
    assert "1935" in source.edition and "1935" in source.license
    assert "printed errata" in source.edition
    assert "unfinished" in source.edition
    assert "only its caption" in source.edition
    data = (ROOT / "site/books/prosas-barbaras.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 298541


def test_prosas_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "edição de 1903, ortografia da época" in html
    assert (html.index(">Pride and Prejudice<")
            < html.index(">Prosas Bárbaras<")
            < html.index(">Quincas Borba<"))
    read = (ROOT / "site/read/prosas-barbaras.html").read_text(
        encoding="utf-8")
    assert "desde 2006" in read
    assert "ficou incompleta" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    assert "LIVRARIA CHARDRON" in book
    assert "Obras do mesmo auctor" in book
    assert "Julgaram os Editores" in book
    assert "o meu reino não é d" in book
    assert "Os problemas na errata foram corrigidos" in book
    assert "ficando todavia incompleto" in book
    assert "THE FULL PROJECT GUTENBERG" not in book
    heads = re.findall(r"<h2>(.*?)</h2>", book)
    assert heads[:3] == ["Obras do mesmo auctor", "INTRODUCÇÃO.",
                         "NOTAS MARGINAES"]
    assert heads[-3:] == ["INDICE", "ERRATA", "Notas"]
    assert "MACBETH" in heads and "A MORTE DE JESUS" in heads
    assert book.count("<p>") > 1200  # paragrafos reais, nao um muro
    assert "<img" not in book
    works = json.loads((ROOT / "site/classics.json").read_text(encoding="utf-8"))["works"]
    assert any(w["title"] == TITLE and w["sha256"] == SHA for w in works)


def test_prosas_is_bundled_offline():
    from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == TITLE)
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
