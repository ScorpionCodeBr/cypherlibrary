"""The reader's appearance wins over a book's running-text styles.

Found by the hidden clients on a bundled classic: the edition
justifies every paragraph and insets it on both sides, extraction
states that as fixed inline declarations, and an inline style
beats an ordinary stylesheet rule -- so choosing left alignment,
a paragraph spacing, or a reading width on the display page
changed nothing in the book itself. The stylesheet now answers
those exact fixed declarations with ``!important`` rules scoped
to what the display page controls (an author ``!important`` rule
beats a non-important inline style, and the declarations this
reader generates are never important). What a book sets apart is
not running text and stays the book's: centred or right-aligned
passages, verse and other preserved line breaks, a fresh page's
gap, a quotation's inset, emphasis.

No browser engine runs in this suite, so these tests prove the
rules as written -- the exact selectors and declarations, the
exemptions, and that a real EPUB page carries the inline
declarations those selectors match -- not a rendered pixel.
"""

import re

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.display import DisplaySettings
from cypherlibrary.reader import _STYLE, Reader

from tests.test_epub_text import chapter, make_book

# Whitespace in the stylesheet is layout; a selector's meaning is
# its characters. Collapse runs so the rules can be named whole.
CSS = re.sub(r"\s+", " ", _STYLE)

RUNNING = (
    'article p:not([style*="text-align:center"], '
    '[style*="text-align:right"],[style*="text-align:end"], '
    '[style*="white-space:pre"],[style*="break-before:page"])')


def test_chosen_alignment_beats_the_books_running_alignment():
    # Left chosen: a block the book justifies reads left, its
    # justified last line included. Preformatted text is in the
    # left rule and never in the justified one.
    assert ('body.align-left article :is(p,li,dt,dd,blockquote,pre, '
            'h2,h3,h4,h5,h6)[style*="text-align:justify"]{ '
            'text-align:left!important}') in CSS
    assert ('[style*="text-align-last:justify"]{ '
            'text-align-last:auto!important}') in CSS
    # Justified chosen: a running block the book sets left or at
    # the logical start reads justified, verse excepted.
    assert ('body.align-justified article :is(p,li,dt,dd,blockquote, '
            'h2,h3,h4,h5,h6):is([style*="text-align:left"], '
            '[style*="text-align:start"])'
            ':not([style*="white-space:pre"]){ '
            'text-align:justify!important}') in CSS
    # Nothing the book centres or sets to the right is ever
    # re-aligned: those declarations appear only as exemptions.
    for rule in re.findall(r"body\.align-[^{]+\{[^}]+\}", CSS):
        if "!important" in rule:
            assert "text-align:center" not in rule
            assert "text-align:right" not in rule
            assert "text-align:end" not in rule


def test_chosen_spacing_and_width_beat_running_paragraph_styles():
    # The three steps, once as the variable the winning rule
    # reads, matching the sample rules' own steps.
    for step, gap in (("compact", ".35em"), ("default", "1em"),
                      ("relaxed", "1.7em")):
        assert f"body.para-{step}{{--para-gap:{gap}}}" in CSS
        assert f"margin-top:{gap};margin-bottom:{gap}" in CSS
    assert (RUNNING + "{ "
            "margin-top:var(--para-gap,1em)!important; "
            "margin-bottom:var(--para-gap,1em)!important; "
            "margin-left:0!important;margin-right:0!important; "
            "width:auto!important;max-width:none!important; "
            "min-width:0!important;line-height:inherit!important}"
            ) in CSS
    # Lists, definitions, and quotations take the chosen leading
    # too; a quotation's own inset is not touched.
    assert ('article :is(li,dt,dd,blockquote)'
            ':not([style*="white-space:pre"]){ '
            'line-height:inherit!important}') in CSS
    assert "blockquote{margin:1rem 0 1rem 1rem" in CSS


def _classic_page(settings=None):
    """One EPUB set the way the bundled classics are set."""
    body = (
        '<p style="text-align:justify;text-indent:1.5em;'
        'margin-left:2em;margin-right:2em;margin-top:0.51em;'
        'line-height:1.1">Corrido <em>itálico</em> justificado '
        'pela edição, espremido dos dois lados.</p>'
        '<h3 style="text-align:center">Título interno</h3>'
        '<p style="text-align:center;margin-top:3em">'
        'Dedicatória centrada.</p>'
        '<p style="text-align:right">Assinatura.</p>'
        '<p style="white-space:pre-wrap;text-align:left;'
        'margin-top:0.2em;line-height:1.1">'
        'Verso um\nverso dois.</p>'
        '<blockquote><p>Citação do livro.</p></blockquote>'
        '<p style="break-before:page;text-align:justify">'
        'Parte nova.</p>'
        '<p style="text-align:left;margin-left:2em;'
        'max-width:20em">Corrido estreito à esquerda.</p>'
        '<ul><li style="text-align:justify;line-height:1.1">'
        'Item justificado.</li></ul>')
    node = Node(name="appearance-shelf")
    record = node.add_work(
        make_book([("c1", "c1.xhtml", chapter("Capítulo", body))]),
        Identity.generate(), title="Clássico", format="epub",
        license="Public domain")
    reader = Reader(node, display=settings) if settings else Reader(node)
    return reader.read_page(record.work_id).decode()


def test_a_classic_carries_exactly_what_the_rules_match():
    settings = DisplaySettings()
    settings.set("default", "serif", "relaxed", "system", "wide",
                 "left", "relaxed", language="en")
    page = _classic_page(settings)
    assert "spacing-relaxed" in page and "width-wide" in page
    assert "align-left para-relaxed" in page
    # The book's stated presentation stays in the page to inspect;
    # these are the fixed declarations the winning rules match.
    assert ('<p style="text-align:justify;text-indent:1.5em;'
            'line-height:1.25;margin-left:2em;margin-right:2em;'
            'margin-top:0.51em">') in page
    assert 'style="text-align:left;margin-left:2em;' \
        'max-width:20em"' in page
    assert '<li style="text-align:justify;line-height:1.25">' in page
    # Structure is untouched: emphasis, the centred title and
    # dedication, the signature, the verse's breaks, the
    # quotation, the fresh page's gap.
    assert "<em>itálico</em>" in page
    # The only inner heading stands directly below the chapter
    # title, whatever level the edition numbered it.
    assert '<h3 style="text-align:center">Título interno</h3>' in page
    assert '<p style="text-align:center;margin-top:3em">' in page
    assert '<p style="text-align:right">Assinatura.</p>' in page
    assert "white-space:pre-wrap" in page
    assert "<blockquote><p>Citação do livro.</p></blockquote>" in page
    assert ('style="text-align:justify;break-before:page;'
            'margin-top:3em"') in page
    # And the page no longer calls this plain text.
    assert "text and structure extracted from the EPUB" in page
    assert "plain text extracted from the EPUB" not in page


def test_display_page_says_the_reader_wins():
    page = Reader(Node(name="display-shelf")).display_page().decode()
    assert "win over the ones a book states" in page
    assert "remain the book's where they are stated" not in page


def test_first_screen_describes_the_real_starter_shelf(monkeypatch):
    # English source and the Portuguese a new reader meets: whole
    # classics, the CC0 texts named as the smaller part, rights
    # stated per work, and no count pinned in words -- the shelf
    # grows, and counting it here would import the bundled books
    # on the launch path.
    english = Reader(Node(name="empty")).home().decode()
    assert "complete public-domain classics in Portuguese" in english
    assert "Machado de Assis" in english
    assert "a few short works written" not in english
    assert "not a great library yet" not in english

    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    reader = Reader(Node(name="vazia"))
    for page in (reader.home().decode(),
                 reader.help_page().decode()):
        assert "clássicos completos de domínio público em " \
            "português" in page
        assert "você" in page
        assert "algumas obras curtas escritas" not in page
        assert "ainda não uma grande biblioteca" not in page
        starter = re.search(
            r"As obras iniciais são clássicos.*?</p>", page, re.S)
        assert starter
        assert not re.search(r"\b\d+ (obras|clássicos)\b",
                             starter.group(0))


def test_cli_seed_help_describes_the_real_starter_shelf(capsys):
    from cypherlibrary.cli import main
    with pytest.raises(SystemExit):
        main(["commons", "--help"])
    out = " ".join(capsys.readouterr().out.split())
    assert "complete Portuguese-language public-domain classics" in out
    assert "not a great library yet" not in out


def test_pre_line_running_text_loses_the_editions_side_inset():
    # Hidden clients, 2026-12-18: every body paragraph of the
    # bundled classics carries margin-left/right:2em inline with
    # white-space:pre-line (author <br> breaks -- verse is
    # pre-wrap), and the running-text rule exempted all
    # white-space:pre, leaving a 360px phone about 198px of
    # text at the extra-large size. The pre-line rule zeroes the
    # side inset and stated measure only; centred/right/end
    # passages are exempt, and verse (pre-wrap) is never named.
    assert ('article p[style*="white-space:pre-line"]:not( '
            '[style*="text-align:center"],[style*="text-align:right"], '
            '[style*="text-align:end"]){ '
            'margin-left:0!important;margin-right:0!important; '
            'width:auto!important;max-width:none!important; '
            'min-width:0!important}') in CSS
    for rule in re.findall(r"[^{}]*white-space:pre-line[^{}]*\{[^}]+\}", CSS):
        assert "pre-wrap" not in rule
        assert "margin-top" not in rule  # the book's gap stays
    # Cascade arithmetic on a 360px phone, from the stylesheet's
    # own numbers: body padding 1.1rem a side, article padding
    # 1.9rem a side (1rem = 16px). With the edition's 4em inset
    # at the extra-large 1.35rem the column was under 200px;
    # with the inset zeroed it is the whole article column.
    assert "padding:0 1.1rem 2.5rem" in CSS
    assert "padding:1.8rem 1.9rem" in CSS
    column = 360 - 2 * 1.1 * 16 - 2 * 1.9 * 16 - 2  # article border
    assert column - 4 * 1.35 * 16 < 200  # what the clients measured
    assert column > 260  # what the reader gets now
