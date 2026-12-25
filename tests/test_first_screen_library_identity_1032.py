"""The first screen is a library, and identity speaks Portuguese.

Hidden clients on the exact published 0.22.0 (2026-12-18) measured
312 words and the legal-length signing paragraph before the first
button on a virgin shelf, "step 2 -- connect to the network" for a
living network that does not exist, a search with filters over zero
works, the reader's own curator page titled ``curator-<hash>`` even
after they had a pen name, and the one starter collection in English
with a confusing double authorship. Order and display only: no truth
removed, no signed record rewritten, anyone else's words untouched.
"""

import re

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader
from cypherlibrary.starter import (STARTER_COLLECTION_NAME,
                                   STARTER_DESCRIPTION)


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _own_reader():
    node = Node(name="identity")
    reader = Reader(node)
    return reader, reader._curator_identity()


def _visible_words(html):
    html = re.sub(r"<details>.*?</details>", " ", html, flags=re.S)
    return re.sub(r"<[^>]+>", " ", html).split()


def test_virgin_shelf_button_first_and_no_search_over_zero():
    reader = Reader(Node(name="virgin"))
    for page in (reader.home().decode(),
                 reader.vitrine_page().decode()):
        # Reconciled by the 0.42.13 common hidden client (ALTA:
        # no search box at all on the empty first screen): the
        # plain box is present, the six filters over zero are not.
        assert '<form action="/search"' in page
        assert '<details class="filters-wrap"' not in page
        assert 'name="lang"' not in page
        assert "Passo 1 de 2" not in page and "Passo 2" not in page
        guide = page[page.index('<div class="empty-shelf">'):]
        button = guide.index("Colocar as obras iniciais")
        # One sentence, the signing fact, then the button: the
        # visible words before it are a welcome, not a contract
        # (312 words stood before the first button in 0.22.0).
        assert len(_visible_words(guide[:button])) < 80
        assert guide.index("Clássicos completos de domínio "
                           "público em português já vêm") < button
        assert guide.index("Os registros delas são assinados "
                           "com a chave desta prateleira") < button
    # The box returns by itself with the first record.
    reader.node.add_work(
        b"um livro", Identity.generate(), title="Um Livro",
        author="Ana Autora", format="txt", license="Public domain")
    assert '<form action="/search"' in reader.home().decode()
    assert '<form action="/search"' in reader.vitrine_page().decode()


def test_no_truth_left_the_first_screen():
    page = Reader(Node(name="virgin")).home().decode()
    for truth in (
            # The whole signing detail, folded but verbatim.
            "Um detalhe honesto antes do clique",
            "a mesma chave que assina o que você publica",
            "não tendo conferido estas edições pessoalmente",
            "catalogado por você (esta prateleira)",
            "Nada sai deste computador, a menos que você ligue a rede",
            # Why nothing arrives by itself, and what ships.
            "não tem catálogo central nem conta para entrar",
            "Machado de Assis, Eça de Queirós e José de Alencar",
            "dedicados ao domínio público (CC0)",
            "Cada obra diz os direitos dela",
            "só no catálogo", "na sua prateleira",
            # The network as it is today, conditional future.
            "A rede é opcional, e hoje ainda não existe uma rede "
            "viva de voluntários",
            "conectar agora pode não encontrar ninguém",
            "nenhum livro daqui depende dela",
            "Se um dia as prateleiras se encontrarem",
            "nada acontece sem você mandar",
            # Optional and reversible, as the old steps said.
            "É opcional, e as obras que você não quiser dá "
            "para remover depois",
            "e dá para desligar de novo"):
        assert truth in page, truth
    # The other doors stay visible, after the button.
    guide = page[page.index('<div class="empty-shelf">'):]
    button = guide.index("Colocar as obras iniciais")
    assert button < guide.index('href="/add"')
    assert button < guide.index("A rede é opcional")


def test_your_curator_page_takes_your_pen_name():
    reader, own = _own_reader()
    reader.node.add_work(
        b"meu artigo", own, title="Meu Artigo",
        author="Leitora Comum", format="txt", license="CC BY 4.0",
        provenance="Written in the LIV reader")
    page = reader.curator_page(own.public_key_hex).decode()
    assert "<h1>Leitora Comum</h1>" in page
    assert "<title>Leitora Comum — CypherLibrary</title>" in page
    assert "nome de pena dos textos que você escreveu aqui" in page
    assert "não é uma conta, nem um nome verificado" in page
    # The code and the full key stay, as technical detail.
    assert "Detalhe técnico — código da chave" in page
    assert own.pseudonym in page
    assert own.public_key_hex in page
    assert page.index("<h1>Leitora Comum</h1>") < \
        page.index(own.pseudonym)


def test_you_without_a_pen_name_and_a_stranger_unchanged():
    reader, own = _own_reader()
    other = Identity.generate()
    # A classic this shelf merely catalogued lends no pen name.
    reader.node.add_work(
        b"classico", own, title="Dom Casmurro",
        author="Machado de Assis", format="txt",
        license="Public domain")
    reader.node.add_work(
        b"alheio", other, title="Livro Alheio", author="Beto",
        format="txt", license="Public domain")
    mine = reader.curator_page(own.public_key_hex).decode()
    assert "<h1>Você (esta prateleira)</h1>" in mine
    assert "<h1>Machado de Assis</h1>" not in mine
    assert "esta página passa a ter esse nome" in mine
    theirs = reader.curator_page(other.public_key_hex).decode()
    assert f"<h1>{other.pseudonym}</h1>" in theirs
    assert "Detalhe técnico" not in theirs


def test_a_pen_name_is_escaped_never_markup():
    reader, own = _own_reader()
    reader.node.add_work(
        b"texto", own, title="Texto", author="Ana <b>X</b>",
        format="txt", license="CC BY 4.0",
        provenance="Written in the LIV reader")
    page = reader.curator_page(own.public_key_hex).decode()
    assert "<h1>Ana &lt;b&gt;X&lt;/b&gt;</h1>" in page
    assert "<h1>Ana <b>" not in page


def test_starter_collection_in_portuguese_record_untouched():
    reader, own = _own_reader()
    collection = reader.node.publish_collection(
        own, STARTER_COLLECTION_NAME, [],
        description=STARTER_DESCRIPTION)
    listing = reader.collections_page().decode()
    assert "Coleção inicial do LIV" in listing
    assert "A prateleira inicial: clássicos de domínio " \
        "público em português" in listing
    assert "veio com o LIV, assinada nesta prateleira com a " \
        "sua chave" in listing
    assert STARTER_COLLECTION_NAME not in listing
    page = reader.collection_page(collection.collection_id).decode()
    assert "<h1>Coleção inicial do LIV</h1>" in page
    assert "Livros de verdade para ler sem internet" in page
    # Both halves of the authorship, explained once.
    assert "não foi você que montou" in page
    assert "assinado com a chave desta prateleira (a sua)" in page
    assert "O registro assinado em si não foi reescrito" in page
    assert "por você (esta prateleira)" not in page
    # The signed original, verbatim under its own summary.
    assert "O nome e a descrição assinados, do jeito que " \
        "foram assinados" in page
    assert STARTER_COLLECTION_NAME in page
    assert STARTER_DESCRIPTION in page
    # And the record itself never moved.
    kept = reader.node.collections[collection.collection_id]
    assert kept.name == STARTER_COLLECTION_NAME
    assert kept.description == STARTER_DESCRIPTION
    # The curator page lists it in Portuguese too.
    assert "Coleção inicial do LIV" in \
        reader.curator_page(own.public_key_hex).decode()


def test_only_the_known_signed_words_are_displayed_translated():
    reader, own = _own_reader()
    other = Identity.generate()
    # Someone else's list under the same name is their words.
    theirs = reader.node.publish_collection(
        other, STARTER_COLLECTION_NAME, [],
        description=STARTER_DESCRIPTION)
    page = reader.collection_page(theirs.collection_id).decode()
    assert f"<h1>{STARTER_COLLECTION_NAME}</h1>" in page
    assert STARTER_DESCRIPTION in page
    assert "Coleção inicial do LIV" not in page
    assert "De quem é esta lista" not in page
    # A starter description that is not exactly today's signed
    # words is shown as signed, never swapped for a translation.
    reader2, own2 = _own_reader()
    older = reader2.node.publish_collection(
        own2, STARTER_COLLECTION_NAME, [],
        description="An older signed description.")
    page2 = reader2.collection_page(older.collection_id).decode()
    assert "<h1>Coleção inicial do LIV</h1>" in page2
    assert "An older signed description." in page2
    assert "A prateleira inicial:" not in page2


def test_the_same_screens_in_english(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "en")
    page = Reader(Node(name="virgin-en")).home().decode()
    assert "Step 1 of 2" not in page and "Step 2" not in page
    assert "The network is optional, and today there is still " \
        "no living network of volunteers" in page
    assert "connecting now may find nobody" in page
    # Same reconciliation as the Portuguese screen: plain box,
    # no filters over zero.
    assert '<form action="/search"' in page
    assert '<details class="filters-wrap"' not in page
    reader, own = _own_reader()
    collection = reader.node.publish_collection(
        own, STARTER_COLLECTION_NAME, [],
        description=STARTER_DESCRIPTION)
    one = reader.collection_page(collection.collection_id).decode()
    assert f"<h1>{STARTER_COLLECTION_NAME}</h1>" in one
    assert "you did not put it together" in one
    assert "The signed record itself was not rewritten" in one
    # Nothing translated, so no original-words fold is needed.
    assert "as signed</summary>" not in one
