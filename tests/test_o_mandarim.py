"""O Mandarim enters the shelf: Eca de Queiros's fantastic
novella (1880) in the 1880 Ernesto Chardron edition, in the
author's lifetime, period spelling. Honest label: the source
copy is old HTML with no marked paragraphs, separated on the
site page by the copy's own double breaks without touching a
word; transcription slips kept exactly; the title page's
ornament did not come as an image. Exact source EPUB."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "3262e7b16c0e7c08e971b6532be35851a7196067f64fb3ad9f508bdead318735"


def test_mandarim_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == "O Mandarim")
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Eça de Queirós", 1900, 1880, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == "O Mandarim")
    assert (source.sha256, source.size, source.format) == (SHA, 142837, "epub")
    assert source.year == 1880
    assert "1880 Livraria" in source.edition
    assert "Ernesto Chardron" in source.edition
    assert "no marked paragraphs" in source.edition
    assert "kept exactly" in source.edition
    data = (ROOT / "site/books/o-mandarim.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 142837


def test_mandarim_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "edição de 1880, ortografia da época" in html
    assert (html.index("read/o-guarani-volume-2.html")
            < html.index(">O Mandarim<")
            < html.index(">O Primo Basílio<"))
    read = (ROOT / "site/read/o-mandarim.html").read_text(encoding="utf-8")
    assert "não marca parágrafos" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    assert "ERNESTO CHARDRON" in book
    assert "chamo-me Theodoro" in book
    assert "nunca mates o Mandarim" in book
    assert "meu semelhante e meu irmão" in book
    assert "silva teixeira" in book  # o colofao da tipografia
    assert re.findall(r"<h2>(.*?)</h2>", book) == [
        "PROLOGO", "I", "II", "III", "IV", "V", "VI", "VII", "VIII"]
    assert book.count("<p>") > 350  # paragrafos reais, nao um muro
    assert "<img" not in book
    works = json.loads((ROOT / "site/classics.json").read_text(encoding="utf-8"))["works"]
    assert any(w["title"] == "O Mandarim" and w["sha256"] == SHA for w in works)


def test_mandarim_is_bundled_offline():
    from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == "O Mandarim")
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
