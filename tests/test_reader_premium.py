"""Premium reader experience: emerald and brass, clear organisation.

The owner judged the installed reader's design, colours, and
organisation from real screenshots and ordered a premium
redesign: the emerald-and-brass palette he chose in every theme
(no brown ground), a shelf of book cards with obvious read /
download actions, search filters labelled in plain Portuguese
with examples, and a welcoming empty shelf with one clear
button and no terminal command anywhere on the common path.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader, _STYLE


@pytest.fixture(autouse=True)
def _portuguese_first(monkeypatch):
    # The suite pins English; these assertions are about the
    # Portuguese a Brazilian reader actually meets.
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)


def _reader_with_work():
    node = Node(name="premium-shelf")
    record = node.add_work(
        "Capítulo um.\n\nComeça devagar.\n".encode("utf-8"),
        Identity.generate(), title="Dom Casmurro",
        author="Machado de Assis", language="pt",
        license="Public domain", format="txt")
    return Reader(node), record


def test_palette_is_emerald_and_brass_in_every_theme():
    for variable in ("--link:#0d5c46", "--gold:#b08a2e",
                     "--mast:#06231a", "--paper:#f7f9f8",
                     "--paper:#050f0b", "--mast-ink:#ffffff",
                     "--gold:#c9a959"):
        assert variable in _STYLE, variable
    for old_brown in ("#14100b", "#7a5410", "#8a6410", "#241c11",
                      "#1e180e", "#5c4a26"):
        assert old_brown not in _STYLE, old_brown


def test_empty_shelf_one_clear_button_no_terminal():
    page = Reader(Node(name="empty")).home().decode()
    assert "Colocar as obras iniciais na prateleira" in page
    assert 'class="primary"' in page
    assert "empty-shelf" in page
    # No terminal command on the common path.
    for command in ("cypherlibrary --data", "commons seed",
                    "python3 cypherlibrary.pyz", "add-many"):
        assert command not in page, command


def test_search_filters_are_labelled_in_plain_portuguese():
    page = Reader(Node(name="empty")).home().decode()
    for label in ("Idioma", "Formato", "Etiqueta", "Autor",
                  "Ano de", "Ano até", "ex.: pt", "ex.: epub, pdf",
                  "dentro dos livros guardados aqui",
                  "só obras guardadas aqui"):
        assert label in page, label
    assert 'class="filters"' in page
    assert 'class="search-row"' in page


def test_shelf_cards_have_cover_and_obvious_action():
    reader, record = _reader_with_work()
    page = reader.home().decode()
    assert "work-card" in page
    assert 'class="cover cover-' in page
    assert "Dom Casmurro" in page
    assert "Machado de Assis" in page
    assert "Ler aqui" in page
    assert f'href="/read/{record.work_id}"' in page
    # Network state is a visible panel, off by default.
    assert "net-strip" in page
    assert "Rede desligada" in page


def test_network_page_explains_before_the_switch_in_portuguese():
    page = Reader(Node(name="empty")).network_page().decode()
    assert page.index("endereço IP fica visível") < \
        page.index("Conectar à rede")
    assert "desligado até você ligar" in page


def test_empty_shelf_welcomes_in_two_numbered_steps():
    page = Reader(Node(name="empty")).home().decode()
    assert "Passo 1 de 2" in page
    assert "Passo 2, quando você quiser" in page
    assert "nada acontece sem você mandar" in page


def test_slash_shortcut_focuses_search():
    # accesskey, not script: the reader stays script-free.
    page = Reader(Node(name="empty")).home().decode()
    assert 'accesskey="/"' in page
    assert "<script>" not in page


def test_no_cream_beige_or_straw_anywhere():
    # Owner, 2026-12-17: no straw/cream/beige colours — modern and
    # elegant: clean white and deep near-black emerald, brass only
    # as a fine accent, contemporary sans typography for the UI.
    for cream in ("#f6f4ea", "#f2ecd8", "#fffefa", "#f5efdc",
                  "#e9f0e2", "#f2df9e"):
        assert cream not in _STYLE, cream
    assert "ui-sans-serif" in _STYLE


def test_filters_start_folded_so_books_are_the_first_screen():
    # Recursive-improvement cycle, hurried user: six empty filter
    # boxes pushed the books below the fold. Filters fold behind
    # a native summary (no script) and unfold by themselves when
    # one is actually narrowing the results.
    from cypherlibrary.search import SearchFilters

    page = Reader(Node(name="empty")).home().decode()
    assert '<details class="filters-wrap">' in page
    assert "<summary>Filtros</summary>" in page
    assert "<script>" not in page

    reader, _record = _reader_with_work()
    narrowed = reader.search(
        "", filters=SearchFilters(languages=("pt",))).decode()
    assert '<details class="filters-wrap" open>' in narrowed
