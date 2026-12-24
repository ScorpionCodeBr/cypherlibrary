"""Inocencia enters the shelf: the posthumous 1906
N. Falcone (S. Paulo) edition, period spelling, illustrated.
Honest label: not a first edition, 1872 conventional beside
the copy's own 1873, the anonymous 1905 preface with its
declared touches and the residual article-43 risk stated,
Norfini's six illustrations with their captions, chapter I's
own subsections II and III, and the copy's CAPITULO XXXVII
where the printed index asks XXVII, kept exactly and never
silently renumbered. The last internal file is titled for
the source license while its body begins mid-Desenlace:
that title must never leak into the novel. Exact source
EPUB, the illustrated variant the pin was taken from."""

import hashlib
import json
import re
from pathlib import Path

from cypherlibrary.classics import CLASSICS, CLASSIC_SOURCES

ROOT = Path(__file__).resolve().parent.parent
SHA = ("aae8733f55017efc1234d0846bbc6e91aadad2d0be812d65c9c2"
       "cf5b3b9590ed")
TITLE = "Inocência"


def all_pages(reader, work_id):
    """Every reading part of a long book, in order: the first
    part's navigation names them all (``?parte=<n>`` up to the
    total), and each part is fetched through the reader exactly
    as a person following that navigation would."""
    first = reader.read_page(work_id).decode()
    total = max((int(number) for number in
                 re.findall(r"\?parte=(\d+)", first)), default=1)
    return [first] + [
        reader.read_page(work_id, part=number).decode()
        for number in range(2, total + 1)]
CHAPTERS = [
    "CAPITULO I — O SERTÃO E O SERTANEJO",
    "CAPITULO II — O VIAJANTE", "CAPITULO III — O DOUTOR",
    "CAPITULO IV — A CASA DO MINEIRO",
    "CAPITULO V — AVISO PREVIO", "CAPITULO VI — INNOCENCIA",
    "CAPITULO VII — O NATURALISTA",
    "CAPITULO VIII — OS HOSPEDES DA MEIA NOITE",
    "CAPITULO IX — O MEDICAMENTO",
    "CAPITULO X — A CARTA DE RECOMMENDAÇÃO",
    "CAPITULO XI — O ALMOÇO", "CAPITULO XII — A APRESENTAÇÃO",
    "CAPITULO XIII — DESCONFIANÇAS", "CAPITULO XIV — REALIDADE",
    "CAPITULO XV — HISTORIAS DE MEYER",
    "CAPITULO XVI — O EMPALAMADO",
    "CAPITULO XVII — O MORPHETICO", "CAPITULO XVIII — IDYLLIO",
    "CAPITULO XIX — CALCULOS E ESPERANÇAS",
    "CAPITULO XX — NOVAS HISTORIAS DE MEYER",
    "CAPITULO XXI — PAPILIO INNOCENTIA",
    "CAPITULO XXII — MEYER PARTE",
    "CAPITULO XXIII — A ULTIMA ENTREVISTA",
    "CAPITULO XXIV — A VILLA DE SANT&#x27;ANNA",
    "CAPITULO XXV — A VIAGEM", "CAPITULO XXVI — RECEPÇÃO CORDIAL",
    # The copy's own slip, kept: the printed index asks XXVII.
    "CAPITULO XXXVII — SCENAS INTIMAS",
    "CAPITULO XXVIII — EM CASA DE CESARIO",
    "CAPITULO XXIX — RESISTENCIA DE CORÇA",
    "CAPITULO XXX — DESENLACE"]


def test_inocencia_is_declared_pinned_and_shelved():
    entry = next(e for e in CLASSICS if e.title == TITLE)
    assert (entry.author, entry.author_death_year,
            entry.first_published_year, entry.language) == (
                "Visconde de Taunay", 1899, 1872, "pt")
    source = next(s for s in CLASSIC_SOURCES
                  if s.classic_title == TITLE)
    assert (source.sha256, source.size, source.format) == (
        SHA, 737915, "epub")
    # The address names the illustrated copy the pin came
    # from, never the lighter file with orphan captions.
    assert source.url.endswith("/pg68635-images.epub")
    assert "not a first edition" in source.edition
    assert "appareceu em 1873" in source.edition
    assert "never silently renumbered" in source.edition
    assert "subsections II and III" in source.edition
    assert "article 43" in source.license
    assert "residual risk declared" in source.license
    assert "Norfini in 1944" in source.license
    data = (ROOT / "site/books/inocencia.epub").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA
    assert len(data) == 737915


def test_inocencia_on_site_with_honest_label():
    html = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert "a cópia diz XXXVII onde o índice pede XXVII" in html
    assert (html.index(">Iaiá Garcia<")
            < html.index(">Inocência<")
            < html.index(">Iracema<"))
    read = (ROOT / "site/read/inocencia.html").read_text(
        encoding="utf-8")
    assert "não é primeira edição" in read
    assert "appareceu em 1873" in read
    assert "limpeza mínima, declarada aqui" in read
    assert "sem renumerar em silêncio" in read
    assert "risco residual dito" in read
    assert "Fonte e direitos" in read
    book = read.split('<details class="fonte">')[0]
    assert "Decimo Primeiro Milheiro" in book
    assert ("Corta extensa e quasi despovoada zona" in book)
    # The whole index, once each: chapter I's subsections are
    # its own h3 II/III, no ghost or deduplicated chapter,
    # the XXXVII kept, the title page out of the headings.
    assert re.findall(r"<h2[^>]*>(.*?)</h2>", book) == (
        ["INDICE", "A José Antonio de Azevedo Castro "
         "AMIGO DE INFANCIA", "PREFACIO"] + CHAPTERS
        + ["EPILOGO — REAPPARECE MEYER", "FIM"])
    assert re.findall(r"<h3>(.*?)</h3>", book) == ["II", "III"]
    assert book.index("CAPITULO I —") < book.index("<h3>II</h3>") \
        < book.index("<h3>III</h3>") \
        < book.index("CAPITULO II — O VIAJANTE")
    # The printed index's III link pointed at chapter IV in
    # the copy; declared cleanup points it at III.
    assert '<a href="#chap03">O doutor</a>' in book
    # 123 notes, clickable both ways, no [N] glued to a word.
    assert len(re.findall(r'href="#Footnote_', book)) == 123
    assert len(re.findall(r'href="#FNanchor_', book)) == 123
    assert len(re.findall(r'id="Footnote_', book)) == 123
    assert not re.search(r"\[\d+\]</a>[A-Za-zÀ-ÿ]", book)
    assert "[1]</a> Chama-se em Matto-Grosso" in book
    # Title page plus six illustrations, caption with figure;
    # the caption repeating the body is not deduplicated.
    assert book.count("<figure>") == 7
    for name in ("rosto-1906", "figura01", "figura02",
                 "figura03", "figura04", "figura05", "figura06"):
        assert (ROOT / f"site/read/inocencia/{name}.jpg").is_file()
        assert f'inocencia/{name}.jpg' in book
    assert book.count(
        "Eram mostras da caridade do mineiro Antonio "
        "Cesario.") >= 2
    # Mid-Desenlace continuation, epilogue and FIM whole;
    # the source license never leaks into the novel.
    assert book.index("Na tarde deste dia, o viajante") \
        < book.index("EPILOGO — REAPPARECE MEYER") \
        < book.index("dormir o somno da eternidade.") \
        < book.index("<h2>FIM</h2>")
    assert "LICENSE" not in book
    assert "Produced by" not in book
    works = json.loads((ROOT / "site/classics.json").read_text(
        encoding="utf-8"))["works"]
    assert any(w["title"] == TITLE and w["sha256"] == SHA
               for w in works)


def test_inocencia_reader_index_and_license_stay_in_place():
    from cypherlibrary import Identity, Node
    from cypherlibrary.reader import Reader
    data = (ROOT / "site/books/inocencia.epub").read_bytes()
    node = Node(name="inocencia")
    record = node.add_work(
        data, Identity.generate(), title=TITLE,
        author="Visconde de Taunay", format="epub",
        license="Public domain")
    # The book reads in parts: the checks below run over the
    # whole book, part by part in order, concatenated.
    reader = Reader(node)
    page = "".join(all_pages(reader, record.work_id))
    start = page.index('<details class="book-index">')
    index = page[start:page.index("</details>", start)]
    # An index entry in another part is a ``?parte=<n>`` link to
    # the same anchor, not a plain fragment; both name the entry.
    labels = [re.sub(r"<[^>]+>", "", inner).strip()
              for _, inner in re.findall(
                  r'<li class="lvl-[0-9]"><a href="'
                  r'(?:[^"]*\?parte=[0-9]+)?#(titulo-[0-9]+)">'
                  r"(.*?)</a>", index, re.S)]
    chapters = [label for label in labels
                if label.startswith("CAPITULO")]
    assert len(chapters) == 30
    assert "CAPITULO XXXVII SCENAS INTIMAS" in chapters
    assert not any("XXVII " in c and "XXXVII" not in c
                   for c in chapters)
    # II/III are chapter I's own subsections, shown between
    # chapters I and II; the real II and III stay, whole.
    assert (labels.index("CAPITULO I O SERTÃO E O SERTANEJO")
            < labels.index("II") < labels.index("III")
            < labels.index("CAPITULO II O VIAJANTE")
            < labels.index("CAPITULO III O DOUTOR"))
    assert labels[-2:] == ["EPILOGO REAPPARECE MEYER", "FIM"]
    # The last file's license <title> never lands mid-novel:
    # every LICENSE stands after the book's last sentence.
    last = page.index("dormir o somno da eternidade.")
    assert page.index("Na tarde deste dia, o viajante") < last
    assert all(m.start() > last
               for m in re.finditer("LICENSE", page))
    assert page.count("<img") >= 7
    assert "Chama-se em Matto-Grosso" in page


def test_inocencia_extractor_keeps_notes_and_end():
    from cypherlibrary import extract_epub_text
    result = extract_epub_text(
        (ROOT / "site/books/inocencia.epub").read_bytes())
    paras = [p for c in result.chapters for p in c.paragraphs]
    assert sum(1 for p in paras
               if re.match(r"\[\d+\]", p)) == 123
    assert any("CAPITULO XXXVII" in p for p in paras)
    assert any(p.startswith("Na tarde deste dia, o viajante")
               for p in paras)
    assert any("dormir o somno da eternidade." in p
               for p in paras)
    assert len(paras) > 2400


def test_inocencia_is_bundled_offline():
    from cypherlibrary.classics_bundled import (
        BUNDLED_CLASSICS, unpack)
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == TITLE)
    assert hashlib.sha256(unpack(entry)).hexdigest() == SHA
