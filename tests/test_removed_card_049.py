"""A removed work's card tells the truth, in plain words (0.4.9).

Search rightly still finds a work the reader removed, but the
generic card had no removed branch: with the network off it said
the copy was simply not here yet, and with the network on it
offered "available on the network — download to read", as if the
reader's own decision had never happened. A removed article's
page contradicted itself the same way, a bundled classic left
incomplete was offered as a network download although its bytes
ship with the software, and an empty search told a non-technical
reader to "sync from more peers" -- a button the app does not
have. Now the card says what happened and points at the record
page, where the way back already lives, and every one of these
screens speaks like a person, with real links.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader
from cypherlibrary.search import SearchFilters
from cypherlibrary.starter import seed_starter


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


def _book(node, title="Livro Que Saiu", **extra):
    return node.add_work(
        f"Texto de {title}.\n".encode(), Identity.generate(),
        title=title, author="Ana Autora", format="txt",
        language="pt", license="Public domain", **extra)


@pytest.mark.parametrize("network_on", [False, True])
def test_removed_book_card_in_search(network_on):
    node = Node(name="removed-card")
    record = _book(node)
    node.unpin(record.work_id)
    reader = Reader(node)
    reader.network.running = network_on
    page = reader.search("Livro Que Saiu").decode()
    assert "você removeu este livro" in page
    assert f'href="/work/{record.work_id}">Trazer de volta</a>' in page
    assert ">Baixar</a>" not in page
    assert "disponível na rede" not in page
    assert "a cópia ainda não está aqui" not in page
    assert "sincronize" not in page.lower()


@pytest.mark.parametrize("network_on", [False, True])
def test_removed_article_card_and_page_do_not_contradict(network_on):
    node = Node(name="removed-article")
    record = node.add_work(
        "# Sobre a prova\n\nTexto.\n".encode(), Identity.generate(),
        title="Artigo Que Saiu", author="Ana Autora", format="md",
        language="pt", license="CC BY 4.0", kind="legal")
    node.unpin(record.work_id)
    reader = Reader(node)
    reader.network.running = network_on
    card = reader.search("Artigo Que Saiu").decode()
    assert "você removeu este artigo" in card
    assert ">Baixar</a>" not in card
    assert "aguardando uma fonte" not in card
    page = reader.work_page(record.work_id).decode()
    assert "Você removeu este artigo da sua prateleira" in page
    assert "ele não volta sozinho — só volta se você pedir" in page
    assert '<a href="/removed">Livros e artigos que você removeu</a>' in page
    assert "Trazer de volta" in page
    # No header badge or paragraph arguing with the notice.
    assert "aguardando uma fonte" not in page
    assert "o download tenta as fontes" not in page
    assert "Todo mundo que sincroniza" not in page
    assert "a sincronização não traz" not in page


def test_incomplete_bundled_classic_card(tmp_path):
    node = Node(path=tmp_path / "shelf", name="ghost-card")
    seed_starter(node, Identity.generate())
    classic = min((r for r in node.records.values()
                   if "classic" in r.tags), key=lambda r: r.size)
    chunk = node.manifests[classic.work_id].chunk_ids[0]
    (node.path / "chunks" / chunk).unlink()
    reopened = Node(path=node.path, name="ghost-card")
    assert not reopened.has_work(classic.work_id)
    assert classic.work_id not in reopened.declined
    reader = Reader(reopened)
    reader.network.running = True  # the old card said "download"
    page = reader.search(classic.title).decode()
    # Held here once, a piece gone since: damage, named as such
    # since the shelf learned to label it (2026-12-18), with the
    # bundled way back on the card itself.
    assert "danificado neste disco" in page
    assert "Ele esteve aqui inteiro" in page
    assert "vem com o próprio LIV" in page
    assert "Trazer de volta do próprio LIV" in page
    assert "disponível na rede — baixe para ler" not in page
    assert ">Baixar</a>" not in page


def test_empty_search_offers_real_paths_without_jargon():
    reader = Reader(Node(name="empty-search"))
    plain = reader.search("livro que nao existe aqui").decode()
    filtered = reader.search(
        "", filters=SearchFilters(languages=("fr",))).decode()
    for page in (plain, filtered):
        assert "A busca só enxerga o que esta prateleira já " \
               "conhece" in page
        # Real paths only: the signed new-books channel, never
        # the not-yet-living network as the way to a missing
        # book (hidden clients on 0.19.0).
        assert '<a href="/channel">Livros novos</a>' in page
        assert "ainda não existe uma rede viva de voluntários" in page
        assert '<a href="/add">adicione um livro que você já ' \
               'tem</a>' in page
        assert "sincronize de mais prateleiras" not in page
        assert "sync from more peers" not in page
    assert "limpe os filtros" in filtered


def test_removed_book_page_and_friends_speak_plainly():
    node = Node(name="plain-removal")
    record = _book(node)
    reader = Reader(node)
    confirm = reader.remove_page(record.work_id).decode()
    assert "ele não volta sozinho nem escondido" in confirm
    node.unpin(record.work_id)
    page = reader.work_page(record.work_id).decode()
    assert "Você removeu este livro da sua prateleira" in page
    assert "ele não volta sozinho — só volta se você pedir" in page
    assert '<a href="/removed">Livros e artigos que você removeu</a>' in page
    removed = reader.removed_page().decode()
    assert "eles não voltam sozinhos — cada um só volta se você " \
           "pedir" in removed
    help_page = reader.help_page().decode()
    assert "ele não volta sozinho nem escondido" in help_page
    assert "até você baixar a cópia dela de outra prateleira" \
           in help_page
    assert '<a href="/network">página da rede</a>' in help_page
    for text in (confirm, page, removed, help_page):
        assert "a sincronização não traz" not in text
        assert "sincronização buscá-la" not in text


def test_catalog_only_stranger_and_held_book_unchanged():
    origin = Node(name="card-origin")
    far = _book(origin, "Livro Longe Daqui")
    node = Node(name="card-reader", accept_work=lambda r: False)
    node.sync_from(origin)  # catalog replicates, chunks do not
    here = _book(node, "Livro Guardado Aqui")
    reader = Reader(node)
    page = reader.search("Livro Longe Daqui").decode()
    assert "só no catálogo — a cópia ainda não está aqui" in page
    assert "você removeu" not in page and "vem com o LIV" not in page
    reader.network.running = True
    page = reader.search("Livro Longe Daqui").decode()
    assert "disponível na rede — baixe para ler" in page
    assert ">Baixar</a>" in page
    page = reader.search("Livro Guardado Aqui").decode()
    assert "na sua prateleira" in page
    assert f'href="/read/{here.work_id}">Ler aqui</a>' in page
    assert far.work_id not in node.declined


def test_held_copy_wins_over_a_declined_entry():
    # Removing prunes the bytes, so declined and held only meet in
    # a hand-edited shelf; a copy really here must keep reading.
    node = Node(name="held-declined")
    record = _book(node, "Livro Ainda Aqui")
    node.declined.add(record.work_id)
    assert node.has_work(record.work_id)
    reader = Reader(node)
    page = reader.search("Livro Ainda Aqui").decode()
    assert f'href="/read/{record.work_id}">Ler aqui</a>' in page
    assert "você removeu este livro" not in page
    assert "Ler aqui" in reader.work_page(record.work_id).decode()


def test_english_is_plain_too(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "en")
    node = Node(name="removed-en")
    record = _book(node, "Book That Left")
    node.unpin(record.work_id)
    reader = Reader(node)
    reader.network.running = True
    page = reader.search("Book That Left").decode()
    assert "you removed this book" in page
    assert ">Download</a>" not in page
    empty = reader.search("nothing like this here").decode()
    assert '<a href="/channel">New books</a>' in empty
    assert "no living network of volunteers yet" in empty
    assert '<a href="/add">add a book you already have</a>' in empty
    assert "sync from more peers" not in empty
    work = reader.work_page(record.work_id).decode()
    assert "it does not come back on its own" in work
    assert '<a href="/removed">Books and articles you removed</a>' in work
