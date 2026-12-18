"""A Queda dum Anjo enters the shelf: the 1866 Livraria de
Campos Junior (Lisboa) edition, in the author's lifetime,
period spelling. Honest label: no first-edition claim, only
what the title page says; the dedication and notes [1]-[21]
are the work's own, no third-party apparatus; the source copy
is an old plain-text transcription whose marks stay in the
exact EPUB, while the site page makes only the minimal
cleanup declared there (subtitle asterisks out, subtitle
joined to its numeral, caret superscripts rendered as
superscripts) without rewriting a word. Exact source EPUB."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = "8686ba92a1dc56311818c65fc8e8db8b12029a0e35a4b842469f281c1a21b453"
TITLE = "A Queda dum Anjo"
CHAPTERS = [
    "I — O heroe do conto", "II — Dois candidatos",
    "III — O demonio parlamentar descobre o anjo",
    "IV — Asneiras da erudição",
    "V — Estreia parlamentar de Calisto",
    "VI — Virtuosas parvoiçadas",
    "VII — Figura, vestido, e outras coisas do homem",
    "VIII — Faz rir o parlamento", "IX — O doutor do Porto",
    "X — O coração do homem", "XI — Santas ousadias!",
    "XII — O anjo custodio", "XIII — Regeneração",
    "XIV — Tentação! Amor! Poesia!",
    "XV — Ecce iterum Crispinus…", "XVI — Quantum mutatus!…",
    "XVII — In Liborium", "XVIII — Vae cair o anjo!",
    "XIX — Ó mulheres!…", "XX — Proh dolor!…",
    "XXI — O mordomo das tres virtudes cardeaes",
    "XXII — Outro abysmo",
    "XXIII — Tenta o seu anjo da guarda salval-o mediante "
    "uma carta da esposa",
    "XXIV — A mulher fatal", "XXV — Perdido!",
    "XXVI — E ella amava-o!",
    "XXVII — A saudade e a sciencia em dialogo",
    "XXVIII — Ingratidão de um deputado",
    "XXIX — O demonio em Caçarelhos", "XXX — Como ella o amava!",
    "XXXI — Vence o demonio! choram os anjos!",
    "XXXII — A virtude de Theodora em paroxismos",
    "XXXIII — Escandalos", "XXXIV — Perdida!…",
    "XXXV — A felicidade infernal do crime",
    "XXXVI — Saldo de contas conjugal"]


def test_queda_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == TITLE)
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Camilo Castelo Branco", 1890, 1866, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == TITLE)
    assert (source.sha256, source.size, source.format) == (
        SHA, 212396, "epub")
    assert source.year == 1866
    assert "no first-edition claim" in source.edition
    assert "plain-text transcription" in source.edition
    assert "not clickable" in source.edition
    assert "no interior illustrations" in source.edition
    assert "not a period cover" in source.edition
    data = (ROOT / "site/books/a-queda-dum-anjo.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 212396


def test_queda_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "transcrição antiga com marcas de texto puro" in html
    assert (html.index(">A Pata da Gazela<")
            < html.index(">A Queda dum Anjo<")
            < html.index(">Adventures of Huckleberry Finn<"))
    read = (ROOT / "site/read/a-queda-dum-anjo.html").read_text(
        encoding="utf-8")
    assert "não afirmamos que seja a primeira edição" in read
    assert "limpeza mínima, declarada aqui" in read
    assert "não são clicáveis" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    assert "LIVRARIA DE CAMPOS JUNIOR" in book
    assert ("Calisto Eloy de Silos e Benevides de Barbuda, "
            "morgado da Agra de Freimas, tem hoje quarenta e "
            "nove annos") in book
    # Numeral+subtitulo, uma vez cada: sem capitulo fantasma do
    # <title> dos arquivos internos, sem cartaz do XV virar
    # capitulo, rosto fora do indice.
    assert re.findall(r"<h2>(.*?)</h2>", book) == (
        ["DEDICATORIA"] + CHAPTERS
        + ["Conclusão", "FIM", "INDICE", "NOTAS"])
    assert not re.findall(r"<h[34]>", book)
    for poster in ("INJUSTIÇA!", "IMMORALIDADE!", "IMMUNDICIE!",
                   "INSULTO!", "INFERNO!"):
        assert f"<p><strong>{poster}</strong></p>" in book
    # Limpeza declarada: sobrescrito de verdade, nenhum ^a no
    # texto (so nos exemplos da ressalva), separadores e
    # abreviaturas da nota [6] como estao.
    assert book.count("<sup>") == 185
    assert "v. ex.<sup>a</sup>" in book
    assert "*O heroe do conto*" not in book
    assert book.count("* * * * *") >= 2
    assert "[~q]" in book and "h[~u]as" in book
    # Fecho, indice impresso e as 21 notas, antes da licenca;
    # o corte nao come a nota [21].
    assert "vantajoso que o do anno passado." in book
    assert "[21] Creio que os grandes effeitos" in book
    assert "THE FULL PROJECT GUTENBERG" not in book
    assert "Produced by" not in book  # creditos na fonte
    assert book.count("<p>") > 1300
    assert "<img" not in book
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == TITLE and w["sha256"] == SHA
               for w in works)


def test_queda_extractor_does_not_break_or_glue():
    from cypherlibrary import extract_epub_text
    result = extract_epub_text(
        (ROOT / "site/books/a-queda-dum-anjo.epub").read_bytes())
    paras = [p for c in result.chapters for p in c.paragraphs]
    heads = [str(b) for c in result.chapters for b in c.blocks
             if getattr(b, "kind", "") == "h2"]
    numerals = [c.split(" — ")[0] for c in CHAPTERS]
    # Capitulo que abre arquivo interno chega como titulo do
    # arquivo ou como titulo guardado; os 36 estao la, e o
    # <title> nao inventa numeral nenhum.
    seen = set(heads) | {c.title for c in result.chapters}
    assert set(numerals) <= seen
    assert [c.title for c in result.chapters
            if c.title in numerals] == [
                "VII", "XII", "XVIII", "XXIV", "XXX", "XXXV"]
    assert any(p.startswith(
        "Calisto Eloy de Silos e Benevides de Barbuda, morgado "
        "da Agra de Freimas, tem hoje quarenta e nove annos")
        for p in paras)
    # Marcas de texto puro nao quebram nem colam palavras.
    assert any("v. ex.^a" in p for p in paras)
    # Nenhuma marca cola a palavra seguinte: ^a/^o so vem
    # seguido de pontuacao, espaco ou fim (o "as" plural a parte).
    assert not any(re.search(r"\^[ao](?![s\W]|$)", p)
                   for p in paras)
    assert "*O heroe do conto*" in paras
    assert any("vantajoso que o do anno passado." in p
               for p in paras)
    assert len(paras) > 1300


def test_queda_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == TITLE)
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
