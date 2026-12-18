"""A Brasileira de Prazins enters the shelf: Camilo Castelo
Branco's last great novel (1882) in the undated Livraria Lelo
(Porto), Coleccao Lusitania edition, old spelling. Honest label:
the edition carries no year on its title page and the year the
source catalogues (1890) is not confirmed by it; introduction,
footnotes and P.S. are the author's own, no third-party apparatus.
Exact source EPUB."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "6f21d5dba2067ffea8e80cb97a46c36e1842b78ed94afe5e88ac66c99ca80a9e"
TITLE = "A Brasileira de Prazins"


def test_prazins_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == TITLE)
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Camilo Castelo Branco", 1890, 1882, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == TITLE)
    assert (source.sha256, source.size, source.format) == (SHA, 430515, "epub")
    assert source.year == 1882
    assert "undated on its title page" in source.edition
    assert "does not confirm" in source.edition
    assert "author's own" in source.edition
    assert "no interior illustrations" in source.edition
    data = (ROOT / "site/books/a-brasileira-de-prazins.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 430515


def test_prazins_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "edição Lélo sem ano no rosto, ortografia antiga" in html
    assert (html.index(">A Brasileira de Prazins<")
            < html.index(">A Capital Federal<"))
    read = (ROOT / "site/read/a-brasileira-de-prazins.html").read_text(
        encoding="utf-8")
    assert "sem ano na página de rosto" in read
    assert "o rosto não confirma" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    assert "LIVRARIA LÉLO" in book
    assert "COLECÇÃO LUSITÂNIA" in book
    assert "amor aos livros antigos" in book
    assert "Celebrou-se o casamento na capella da quinta da Retorta" in book
    assert "S. Miguel de Seide, dezembro de 1882" in book
    assert "THE FULL PROJECT GUTENBERG" not in book
    heads = re.findall(r"<h2>(.*?)</h2>", book)
    assert heads[:3] == ["INDICE", "INTRODUCÇÃO", "I"]
    assert heads[-3:] == ["XX", "CONCLUSÃO", "P.S."]
    assert len(heads) == 24
    assert book.count("<p>") > 900  # paragrafos reais, nao um muro
    assert "<img" not in book
    works = json.loads((ROOT / "site/classics.json").read_text(encoding="utf-8"))["works"]
    assert any(w["title"] == TITLE and w["sha256"] == SHA for w in works)


def test_prazins_is_bundled_offline():
    from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == TITLE)
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
