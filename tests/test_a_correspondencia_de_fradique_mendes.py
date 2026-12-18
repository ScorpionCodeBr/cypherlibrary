"""A Correspondencia de Fradique Mendes enters the shelf: the
semi-posthumous 1900 Livraria Chardron (Porto) edition, period
spelling. Honest label: the author died in 1900 and did not
publish the book in his lifetime; the edition repeats the number
III in the Memorias and it stays exactly so, never renumbered;
the letters' '(Trad.)' marks are the work's own fiction and the
three final notes are the narrator's, no third-party apparatus.
Exact source EPUB."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "8f2a69e9ee9a59d2773b7dfe3075c0c10eed76136b8b2544806534af29d1ff70"
TITLE = "A Correspondência de Fradique Mendes"


def test_fradique_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == TITLE)
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Eça de Queirós", 1900, 1900, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == TITLE)
    assert (source.sha256, source.size, source.format) == (SHA, 235671, "epub")
    assert source.year == 1900
    assert "semi-posthumous" in source.edition
    assert "repeats the number III" in source.edition
    assert "never" in source.edition and "renumbered" in source.edition
    assert "no interior illustrations" in source.edition
    assert "not a period cover" in source.edition
    data = (ROOT / "site/books/a-correspondencia-de-fradique-mendes.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 235671


def test_fradique_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "semipóstuma, ortografia da época; a edição repete o número III" in html
    assert (html.index(">A Cidade e as Serras<")
            < html.index(">A Correspondência de Fradique Mendes<")
            < html.index(">A Escrava Isaura<"))
    read = (ROOT / "site/read/a-correspondencia-de-fradique-mendes.html").read_text(
        encoding="utf-8")
    assert "não o publicou em vida" in read
    assert "sem renumerar" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    assert "LIVRARIA CHARDRON" in book
    assert "A minha intimidade com Fradique Mendes começou em 1880" in book
    # Os dois III das Memorias, distintos, nenhum fundido nem renumerado.
    assert "Alguns annos passaram" in book
    assert "Durante annos não tornei a encontrar Fradique Mendes" in book
    # Titulos orfaos de fim de chunk (VI/IX/XIII/XVI) com a carta certa.
    for carta, quem in (("VI", "a ramalho ortigão"),
                        ("IX", "A CLARA..."),
                        ("XIII", "a clara..."),
                        ("XVI", "a clara")):
        assert f"<h3>{carta}</h3>\n<p>{quem}</p>" in book, carta
    # Marcador de pagina a meio de frase nao vaza nem parte a frase.
    assert "uma ondulação da sêda" in book
    assert sorted(set(re.findall(r"\[\d+\]", book))) == [
        "[1]", "[244]", "[2]", "[3]"]  # notas do livro + a ressalva
    # Fecho e as tres notas, antes da licenca da fonte.
    assert "que beijo com submissão" in book
    assert "Versos e Prosas de Fradique Mendes" in book
    assert "O velho creado de quarto de Fradique Mendes" in book
    assert "THE FULL PROJECT GUTENBERG" not in book
    assert re.findall(r"<h2>(.*?)</h2>", book) == [
        "FRADIQUE MENDES (MEMORIAS E NOTAS)", "AS CARTAS"]
    heads = re.findall(r"<h3>(.*?)</h3>", book)
    assert heads == ["I", "II", "III", "III", "IV", "V", "VI", "VII",
                     "I", "II", "III", "IV", "V", "VI", "VII", "VIII",
                     "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI"]
    assert book.count("<p>") > 400  # paragrafos reais, nao um muro
    assert "<img" not in book
    works = json.loads((ROOT / "site/classics.json").read_text(encoding="utf-8"))["works"]
    assert any(w["title"] == TITLE and w["sha256"] == SHA for w in works)


def test_fradique_is_bundled_offline():
    from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == TITLE)
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
