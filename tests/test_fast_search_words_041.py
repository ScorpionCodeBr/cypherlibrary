"""First search inside the books must not build the reading showing.

Measured before this change on the 19 bundled classics: ~68 seconds
of CPU extracting search segments, because full-text search reused
the whole EPUB showing (stylesheet cascade per element, emphasis,
layout, images, links) to recover only words. ``extract_epub_words``
walks for words under the same hostile-input bounds; these tests pin
the bounds, the hiding rules, and word equivalence on a real classic
(the only words the showing has that search lacks are its generated
list markers and table separators).
"""

import io
import time
import zipfile
from collections import Counter

import pytest

from cypherlibrary import epub_text
from cypherlibrary.epub_text import (
    EpubTextError, extract_epub_text, extract_epub_words)
from cypherlibrary.fulltext import extract_segments, match_segments

CONTAINER = """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf"
    media-type="application/oebps-package+xml"/></rootfiles>
</container>"""


def make_book(chapters):
    manifest = "".join(
        f'<item id="{cid}" href="{href}" '
        f'media-type="application/xhtml+xml"/>'
        for cid, href, _ in chapters)
    spine = "".join(f'<itemref idref="{cid}"/>' for cid, _, _ in chapters)
    opf = f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:title>Teste</dc:title></metadata>
  <manifest>{manifest}</manifest><spine>{spine}</spine>
</package>"""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr("META-INF/container.xml", CONTAINER)
        archive.writestr("OEBPS/content.opf", opf)
        for _, href, content in chapters:
            if content is not None:
                archive.writestr("OEBPS/" + href.split("#")[0], content)
    return buffer.getvalue()


def chapter(body, title="Capítulo"):
    return ('<?xml version="1.0" encoding="utf-8"?>'
            '<html xmlns="http://www.w3.org/1999/xhtml">'
            f"<head><title>{title}</title></head>"
            f"<body>{body}</body></html>")


def test_words_only_never_script_style_or_chrome():
    book = make_book([("c1", "c1.xhtml", chapter(
        "<h1>Capítulo Um</h1>"
        "<p>A biblio<em>teca</em> livre</p><p>segundo parágrafo</p>"
        "<script>palavrasecreta()</script><style>.x{color:red}</style>"
        "<nav>menuoculto</nav><template>moldeoculto</template>"
        "<noscript>semscript</noscript>"
        '<svg xmlns="http://www.w3.org/2000/svg"><text>desenho</text></svg>'
        "<table><tr><td>alfa</td><td>beta</td></tr></table>"))])
    [(title, words)] = extract_epub_words(book)
    assert title == "Capítulo Um"
    # Inline markup never splits a word; blocks and cells always do.
    assert "biblioteca livre segundo" in words
    assert "alfa beta" in words
    assert "Capítulo Um" in words  # the heading stays searchable
    for gone in ("palavrasecreta", "color", "menuoculto", "moldeoculto",
                 "semscript", "desenho"):
        assert gone not in words


def test_inline_hiding_honoured_reshown_descendant_back():
    book = make_book([("c1", "c1.xhtml", chapter(
        "<p>visível</p>"
        '<p style="display: none">sumidoum</p>'
        "<p hidden=\"hidden\">sumidodois</p>"
        '<p style="opacity: 0">sumidotres</p>'
        '<div style="visibility: hidden">sumidoquatro'
        '<p style="visibility: visible">devolta</p></div>'))])
    [(_, words)] = extract_epub_words(book)
    assert "visível" in words and "devolta" in words
    for gone in ("sumidoum", "sumidodois", "sumidotres", "sumidoquatro"):
        assert gone not in words


def test_hostile_chapters_skipped_rest_still_searches(monkeypatch):
    deep = "<div>" * 200 + "fundo" + "</div>" * 200
    book = make_book([
        ("e", "e.xhtml",
         '<?xml version="1.0"?><!DOCTYPE html [<!ENTITY x "bomba">]>'
         "<html><body><p>&x;</p></body></html>"),
        ("d", "d.xhtml", chapter(deep)),
        ("x", "../fora.xhtml", None),
        ("c", "c.xhtml", chapter("<h1>Bom</h1><p>texto são</p>")),
    ])
    assert extract_epub_words(book) == [("Bom", "Bom texto são")]
    with pytest.raises(EpubTextError):
        extract_epub_words(b"not a zip at all")
    monkeypatch.setattr(epub_text, "MAX_TEXT_CHARS", 10)
    big = make_book([("c", "c.xhtml",
                      chapter("<p>" + "palavra " * 100 + "</p>"))])
    assert sum(len(w) for _, w in extract_epub_words(big)) == 10


def test_html_chapter_fallback_same_rules():
    book = make_book([("c", "c.xhtml",
        "<html><head><title>Do Cabeçalho</title></head><body>"
        "<p>sem fechar<script>segredo()</script>"
        "<p style='display:none'>sumido</body></html>")])
    [(title, words)] = extract_epub_words(book)
    assert title == "Do Cabeçalho"
    assert "sem fechar" in words
    assert "segredo" not in words and "sumido" not in words


def test_real_classic_same_words_far_less_cpu():
    from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == "Cinco minutos")
    data = unpack(entry)
    start = time.process_time()
    fast = extract_epub_words(data)
    fast_cpu = time.process_time() - start
    start = time.process_time()
    showing = extract_epub_text(data)
    full_cpu = time.process_time() - start
    old = [(c.title, " ".join(c.paragraphs))
           for c in showing.chapters if c.paragraphs]
    # Search segments split at every stated heading, where the
    # reading showing keeps one chapter per spine file: every old
    # chapter name still stands, and the chapters inside a file
    # (I, II, III... under one title page) name their own words
    # instead of the file's first heading naming them all.
    assert {t for t, _ in old} <= {t for t, _ in fast}
    assert {"I", "II", "III"} <= {t for t, _ in fast}
    assert len(fast) > len(old)
    missing = (Counter(" ".join(w for _, w in old).split())
               - Counter(" ".join(w for _, w in fast).split()))
    # Only the showing's generated markers/separators may be absent.
    assert set(missing) <= {"*", "|"}, missing
    assert fast_cpu < full_cpu / 3, (fast_cpu, full_cpu)


def test_search_segments_find_capitu_in_bundled_book():
    from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == "Dom Casmurro")
    segments = extract_segments("epub", unpack(entry))
    assert sum(len(w) for _, w in segments) > 350_000
    assert match_segments(segments, "capitu") is not None
