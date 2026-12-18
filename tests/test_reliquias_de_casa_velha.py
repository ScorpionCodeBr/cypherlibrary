"""Reliquias de Casa Velha enters the shelf: Machado de Assis's
penultimate book (1906) -- the sonnet to Carolina, the stories
including 'Pae contra mae', critical pages and two comedies -- in
the 1906 H. Garnier edition, the year of the original publication
and in the author's lifetime, period spelling. Honest label: the
source copy carries two transcription notes (obvious publisher
errors corrected by the source, index moved to the front), kept
exactly at the end of the book; nothing else was corrected here.
The EPUB is the exact source copy; the reading page keeps every
piece in spine order, the publisher's advertisement and title
page as text, out of the chapter index."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "76ba5c1bd802823674e8307acfa86dc96ba29709fc145ae7bdc1d788dac99c24"


def test_reliquias_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS
                 if e.title == "Relíquias de Casa Velha")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Machado de Assis", 1908, 1906, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "Relíquias de Casa Velha")
    assert (source.sha256, source.size, source.format) == (
        SHA, 250032, "epub")
    assert source.year == 1906
    assert "1906 H. Garnier" in source.edition
    assert "two transcription notes" in source.edition
    assert "nothing else was corrected" in source.edition
    data = (ROOT / "site/books/reliquias-de-casa-velha.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 250032


def test_reliquias_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "edição de 1906, ortografia da época" in html
    assert (html.index(">Quincas Borba<")
            < html.index(">Relíquias de Casa Velha<")
            < html.index(">Triste Fim de Policarpo Quaresma<"))
    read = (ROOT / "site/read/reliquias-de-casa-velha.html").read_text(
        encoding="utf-8")
    assert "duas notas de transcrição" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    # The whole book, in spine order, period spelling intact.
    assert "ACABA DE SER PUBLICADO" in book  # publisher's ad, as issued
    assert "H. GARNIER, LIVREIRO-EDITOR" in book
    assert "A escravidão levou comsigo officios" in book
    assert "tudo isto é botanica applicada" in book
    assert "Os erros óbvios do editora foram corrigidos" in book
    assert (book.index("<h2>INDICE</h2>")
            < book.index("<h2>Pae contra Mãe</h2>")
            < book.index("<h2>Licção de botanica</h2>")
            < book.index("<h2>Notas</h2>"))
    assert book.count("<h2>") == 16
    assert book.count("<h3>") == 41
    heads = re.findall(r"<h[23]>(.*?)</h[23]>", book)
    assert not any("GARNIER" in h or "PUBLICADO" in h for h in heads)
    assert "<img" not in book
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == "Relíquias de Casa Velha"
               and w["sha256"] == SHA for w in works)


def test_reliquias_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS
                 if e[0] == "Relíquias de Casa Velha")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
