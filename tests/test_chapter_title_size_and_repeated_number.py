"""A chapter title is never smaller than the book, and a chapter
number the edition really repeats stays in the site index.

Hidden clients (2026-12-18): the 0.16.0 reading size sized
``article h1/h2/h3`` in ``em`` but left h4/h5/h6 to the browser
defaults, so A Brasileira de Prazins -- whose chapters are h6 --
showed a 15.3px chapter over a 22.9px body at extra large, for
exactly the low-vision reader the size exists for.  The note
inside the article stayed a fixed .92rem and, as first paragraph,
took the drop cap meant for the book.  On the site, the index
script dropped any heading equal to the previous one, erasing the
legitimate second III of A Correspondencia de Fradique Mendes.

Measured on the real site pages: title-page repeats have at most
831 characters of text between the headings (A Capital Federal);
real repeated chapters have over 20,000 (Fradique III 33,056,
O Primo Basilio IV/IV/IV, Memorial de Aires 1889).  The script
now deduplicates only nearby repeats.
"""

import html as html_mod
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
READER = (ROOT / "cypherlibrary" / "reader.py").read_text(
    encoding="utf-8")
INDICE = ROOT / "site" / "read" / "indice.js"


def _rule(selector):
    match = re.search(
        re.escape(selector) + r"\{([^}]*)\}", READER, re.S)
    assert match, selector
    return re.sub(r"\s+", "", match.group(1))


def test_every_chapter_heading_scales_with_the_book():
    # h3-h6 in em, at least the body size: a chapter marked h6 by
    # its edition is never smaller than the text under it, at any
    # reading size the reader chose.
    rule = _rule("article h3,article h4,article h5,article h6")
    size = float(re.search(r"font-size:([\d.]+)em", rule).group(1))
    assert size >= 1.0
    for level in (1, 2):
        assert "em" in _rule(f"article h{level}")
    # No later article rule shrinks a heading back in rem/px.
    for selector, body in re.findall(
            r"(article[^{]*h[1-6][^{]*)\{([^}]*)\}", READER):
        assert not re.search(r"font-size:[\d.]+(rem|px|pt)", body), \
            selector


def test_the_note_scales_and_never_takes_the_drop_cap():
    assert re.search(r"font-size:[\d.]+em", _rule("article .meta"))
    undo = _rule("article>p.meta:first-of-type::first-letter")
    assert "float:none" in undo and "font-size:inherit" in undo
    # The book's own drop cap rule is still there for a work whose
    # first paragraph is the work itself.
    assert "article>p:first-of-type::first-letter" in READER


def _fold(text):
    text = re.sub(r"\s+", " ", html_mod.unescape(
        re.sub("<[^>]+>", "", text))).strip().lower()
    text = "".join(c for c in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _repeated(page):
    text = (ROOT / "site" / "read" / page).read_text(
        encoding="utf-8")
    heads = [(m.start(), m.end(),
              re.sub(r"\s+", " ", html_mod.unescape(
                  re.sub("<[^>]+>", "", m.group(2)))).strip())
             for m in re.finditer(
                 r"<h([234])[^>]*>(.*?)</h\1>", text, re.S)]
    out = []
    for a, b in zip(heads, heads[1:]):
        if _fold(a[2]) and _fold(a[2]) == _fold(b[2]):
            between = re.sub(r"\s+", " ", html_mod.unescape(
                re.sub("<[^>]+>", "", text[a[1]:b[0]]))).strip()
            out.append((a[2], len(between)))
    return out


def test_real_pages_keep_the_threshold_honest():
    # Title-page repeats stay near; real chapters stay far.  If a
    # future page lands between, this fails and the threshold is
    # re-measured instead of trusted.
    near = _repeated("a-capital-federal.html")
    assert near and all(n < 2000 for _, n in near), near
    for page, name in (
            ("a-correspondencia-de-fradique-mendes.html", "III"),
            ("o-primo-basilio.html", "IV"),
            ("memorial-de-aires.html", "1889")):
        far = [n for title, n in _repeated(page) if title == name]
        assert far and all(n >= 2000 for n in far), (page, far)


def test_site_pages_carry_the_whole_chapters():
    # The static pages were never missing the chapters the app
    # index lost: the script reads the DOM, and the DOM is whole.
    def heads(page):
        text = (ROOT / "site" / "read" / page).read_text(
            encoding="utf-8")
        return [re.sub(r"\s+", " ", html_mod.unescape(
            re.sub("<[^>]+>", "", m.group(2)))).strip()
            for m in re.finditer(
                r"<h([234])[^>]*>(.*?)</h\1>", text, re.S)]
    maias = heads("os-maias.html")
    assert maias.count("III") == 2 and "X" in maias
    assert maias.count("VIII") == 2
    isaura = heads("a-escrava-isaura.html")
    assert "Capitulo XXII." in isaura and "FIM" in isaura
    capital = heads("a-capital-federal.html")
    assert all(n in capital for n in
               ("I", "VII", "XIV"))
    ramires = heads("a-ilustre-casa-de-ramires.html")
    assert "VIII" in ramires and "FIM" in ramires


@pytest.mark.skipif(shutil.which("node") is None,
                    reason="node not available")
def test_the_script_itself_keeps_far_and_drops_near():
    script = (
        "const m=require(process.argv[1]);"
        "console.log(JSON.stringify([m.PERTO,"
        "m.vale('III','livro','autor','iii',33056),"
        "m.vale('III','livro','autor','iii',25),"
        "m.vale('III','livro','autor','iii'),"
        "m.vale('IV','livro','autor','iii',0),"
        "m.vale('DO MESMO AUCTOR','l','a','do mesmo auctor',831)"
        "]));")
    out = subprocess.run(
        ["node", "-e", script, str(INDICE)],
        capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == \
        [2000, True, False, False, True, False]
