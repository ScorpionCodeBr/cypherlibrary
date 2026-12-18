"""Consent before the button, a heading per book, an alert that
lands.

Hidden clients, 2026-12-18, on the exact 0.24.0: on the showcase
the words about signing the starter works stood after "Read now"
in the document, so whoever walks by Tab or screen reader could
press the button before hearing what the first press signs; the
shelf carried no heading per book and dozens of links all called
only "Read here"; a refused form was a plain paragraph, with no
alert, no focus, no anchor; and the stocking page's reload
dropped focus at the top of the masthead each time. No script
runs here, so every answer is plain HTML: document order,
headings at the level that is true where the list stands,
accessible names that keep the visible words first, an alert
paragraph that takes the focus, and a count that does the same
on each reload -- still no pretend live region, because nothing
changes in place.

Left standing, deliberately: the chapter outline of an edition
that sets its numeral deeper than its title (numeral under the
previous chapter's title). The shown levels are one map per
source level for the whole showing, so telling a numeral from a
real subsection needs per-block overrides walked with the index
anchors, a renderer-cache version bump, and a visual answer for
a numeral promoted to title size -- its own front, not a rider
on this one.
"""

import re
import time

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import (
    SHOWCASE_TITLE, Reader, _card_heading_level)
from cypherlibrary.reading import ReadingEntry, ReadingState


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


def _book(node, title, identity=None):
    return node.add_work(
        f"Texto de {title}.\n".encode(),
        identity or Identity.generate(),
        title=title, author="Ana Autora", format="txt",
        language="pt", license="Public domain")


def _levels(page):
    return [int(level) for level in
            re.findall(r"<h([1-6])[\s>]", page)]


def _no_skipped_level(page):
    levels = _levels(page)
    return all(after <= before + 1
               for before, after in zip(levels, levels[1:]))


def test_showcase_consent_stands_before_the_button():
    page = Reader(Node(name="vitrine-1202")).vitrine_page().decode()
    note = page.find("Na primeira vez, as obras iniciais vêm junto")
    button = page.find(">Ler agora</button>")
    form = page.find('action="/showcase/read"')
    assert 0 < note < form < button
    assert "assinadas com a chave desta prateleira" in page


def test_showcase_already_here_asks_no_consent_again():
    node = Node(name="vitrine-pronta-1202")
    _book(node, SHOWCASE_TITLE)
    page = Reader(node).vitrine_page().decode()
    assert ">Ler agora</a>" in page
    assert "Na primeira vez, as obras iniciais vêm junto" not in page


def test_shelf_books_are_headings_and_actions_are_named():
    node = Node(name="prateleira-1202")
    identity = Identity.generate()
    titles = [f'Livro "Aspas" {i} <b>' for i in range(5)]
    for title in titles:
        _book(node, title, identity)
    page = Reader(node).home().decode()
    # Page, Books, the labelled shelf, then one heading per book:
    # no level skipped, no card title left a plain div.
    assert _levels(page)[:3] == [1, 2, 3]
    assert page.count('<h4 class="work-title">') == 5
    assert '<div class="work-title">' not in page
    assert _no_skipped_level(page)
    # Every "Ler aqui" keeps its visible words and adds its book,
    # quotes and markup in a catalog title escaped, never live.
    labels = re.findall(r'aria-label="(Ler aqui: [^"]+)"', page)
    assert len(labels) == 5 and len(set(labels)) == 5
    assert ('aria-label="Ler aqui: Livro &quot;Aspas&quot; 0 '
            '&lt;b&gt;"') in page
    assert page.count(">Ler aqui</a>") == 5
    # The heading carries the card's look, not a section's: the
    # gold rule and the section margins are reset in the style.
    style = page.split("<style>")[1].split("</style>")[0]
    rule = style.split(".work-title{")[1].split("}")[0]
    assert "margin:0" in rule and "border-bottom:0" in rule
    assert "color:inherit" in rule


def test_search_and_reading_cards_sit_at_their_true_level():
    node = Node(name="niveis-1202")
    record = _book(node, "Livro Procurado")
    reader = Reader(node)
    found = reader.search("Livro Procurado").decode()
    # Results stand under the page's own title, no section above.
    assert '<h2 class="work-title">' in found
    assert _no_skipped_level(found)
    assert 'aria-label="Ler aqui: Livro Procurado"' in found

    state = ReadingState(None)
    state.entries[record.work_id] = ReadingEntry(
        record.work_id, "reading", 40, "", updated=1)
    shelf = Reader(node, reading=state).home().decode()
    # The reading card under its section, the catalog card under
    # its labelled shelf; both actions named, nothing skipped.
    assert '<h3 class="work-title">' in shelf
    assert '<h4 class="work-title">' in shelf
    assert _no_skipped_level(shelf)
    assert ('aria-label="Continuar de onde você parou: '
            'Livro Procurado"') in shelf


def test_a_caller_cannot_smuggle_a_heading_level():
    assert _card_heading_level(2) == 2
    assert _card_heading_level(4) == 4
    for hostile in (1, 7, True, "2", "2><script", None):
        assert _card_heading_level(hostile) == 3


def test_removed_books_are_headings_too():
    node = Node(name="removidos-1202")
    record = _book(node, "Livro Que Saiu")
    node.unpin(record.work_id)
    page = Reader(node).removed_page().decode()
    assert '<h2 class="work-title">' in page
    assert _no_skipped_level(page)


def test_a_refused_form_is_an_alert_that_takes_the_focus():
    reader = Reader(Node(name="erro-1202"))
    page = reader.add_page(
        error="o título <script> faltou").decode()
    assert ('<p role="alert" id="erro" tabindex="-1" autofocus>'
            "<strong>Não deu certo:</strong> "
            "o título &lt;script&gt; faltou</p>") in page
    assert page.count("autofocus") == 1
    # The same refusal, on the other flows that refuse.
    for other in (
            reader.write_page(error="sem texto").decode(),
            reader.network_page(error="sem rede").decode(),
            reader.channel_page(error="sem canal").decode(),
            reader.collection_form_page(error="sem nome").decode()):
        assert '<p role="alert" id="erro" tabindex="-1" autofocus>' \
            in other
        assert other.count("autofocus") == 1


def test_one_focus_per_page_when_a_proven_flow_already_claims_it():
    reader = Reader(Node(name="foco-1202"))
    # A refused batch focuses its file picker; the single-book
    # refusal beside it stays an alert, never a second claim.
    page = reader.add_page(
        error="um livro", batch_error="o lote").decode()
    assert '<p role="alert" id="erro" tabindex="-1">' in page
    assert page.count("autofocus") == 1
    assert 'accept=".epub,.pdf,.txt,.md" autofocus' in page


def test_stocking_count_takes_the_focus_and_says_so():
    reader = Reader(Node(name="abastecendo-1202"))
    job = {"done": 12, "total": 41, "current": "Dom Casmurro",
           "started": time.monotonic()}
    page = reader._stocking_state_page("passo", job).decode()
    assert ('<p class="reading-strip" id="estado" '
            'tabindex="-1" autofocus><strong>12 de 41') in page
    assert '<progress value="12" max="41">' in page
    assert "o foco pousa na contagem a cada vez" in page
    assert "leitor de tela recomeça" in page
    # Still no script and no pretend live region: nothing here
    # changes in place, and the stop link stays on the page.
    assert "<script" not in page and "aria-live" not in page
    assert "Parar de atualizar sozinha" in page
    assert page.count("autofocus") == 1
    manual = reader._stocking_state_page(
        "passo", job, automatic=False).decode()
    assert 'id="estado" tabindex="-1" autofocus' in manual
    assert 'http-equiv="refresh"' not in manual
    # The starting breath lands the same way.
    starting = reader._stocking_state_page(
        "passo", {"done": 0, "total": 0, "current": "",
                  "started": time.monotonic()}).decode()
    assert 'id="estado" tabindex="-1" autofocus' in starting
