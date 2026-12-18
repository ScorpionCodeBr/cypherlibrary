"""A damaged book does not vanish dressed as a network copy.

Hidden clients on the exact published 0.28.0: the record page of
a book hurt on disk told the whole truth, and nobody ever saw
it.  On reopening, neither the showcase nor the shelf mentioned
damage at all; the reader's own book left its shelf and stood
under "Available on the network" as "catalog only -- the copy
is not here yet", false in both halves (it was here whole, and
no living network holds it).  The state was known at load --
presence of pieces, no hashing -- so now it is labelled where
the reader looks: a quiet counted line on the showcase and the
shelf, a "Damaged on this disk" group first, a plain-text seal
and the real way back on every card, reading cards included.
Damaged works are counted apart: never among the works held
here, never dropped from the arithmetic.

The cheap honesties from the same round ride along: a zero in
this book names the whole-word rule that bit, the occurrence
bar mid-book keeps its partial-showing qualification, and the
safety-copy warning, when the copy open in memory still
verifies whole, says "do not close LIV yet" and offers the
verified download instead of advising a file the reader may
not have.  No silent repair is attempted.
"""

import re
from types import SimpleNamespace

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.backup import DamagedWork
from cypherlibrary.reader import Reader

from test_book_end import shelf as book_shelf
from test_search_never_swears_in_part import partial_epub


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


def _book(node, title, text=None):
    return node.add_work(
        (text or f"Texto inteiro de {title}. " * 500).encode(),
        Identity.generate(), title=title, author="Ana Autora",
        format="txt", language="pt", license="Public domain")


def _hurt(node, record):
    # A piece the disk lost; a tampered one is dropped the same
    # way when the shelf loads, because its bytes fail their name.
    del node.chunks[node.manifests[record.work_id].chunk_ids[0]]


def _mixed_shelf():
    origin = Node(name="damage-origin")
    far = _book(origin, "Livro Longe Daqui")
    node = Node(name="damage-reader", accept_work=lambda r: False)
    node.sync_from(origin)  # catalog only, really never here
    whole = _book(node, "Livro Sao Aqui")
    hurt = _book(node, "Meu Diario")
    _hurt(node, hurt)
    return node, whole, hurt, far


def _section(page, heading):
    found = re.search(
        re.escape(heading) + r'<span class="count">(\d+)</span>'
        r"</h3>(.*?)(?=<h3 class=\"shelf-group\">|<h2>|$)",
        page, re.S)
    assert found, heading
    return found.group(1), found.group(2)


def test_the_damaged_book_stands_first_labelled_not_on_the_network():
    node, whole, hurt, _far = _mixed_shelf()
    page = Reader(node).home().decode()
    # Counted apart, in words: held excludes it, damage names it.
    assert "1 obra guardada aqui" in page
    assert "1 obra desta prateleira está danificada neste disco" \
        in page
    assert "não entra na conta das obras guardadas aqui" in page
    count, damaged = _section(page, "Danificados neste disco")
    assert count == "1" and "Meu Diario" in damaged
    assert "danificado neste disco" in damaged
    assert "Ele esteve aqui inteiro" in damaged
    assert "nunca chegou" in damaged
    # The real ways back, on the card, no peer promised.
    assert "arquivo original" in damaged
    assert "cópia de segurança de antes do dano" in damaged
    assert "Ver o caminho de volta" in damaged
    assert "a cópia ainda não está aqui" not in damaged
    assert ">Baixar</a>" not in damaged
    # First group on the shelf, before the reader's own.
    assert page.index("Danificados neste disco") \
        < page.index("Minha prateleira")
    # The network group holds only the book that never arrived.
    count, network = _section(page, "Disponíveis na rede")
    assert count == "1" and "Livro Longe Daqui" in network
    assert "Meu Diario" not in network
    assert "só no catálogo — a cópia ainda não está aqui" in network
    # The whole book is untouched by any of this.
    count, mine = _section(page, "Minha prateleira")
    assert count == "1" and "Livro Sao Aqui" in mine
    assert f'href="/read/{whole.work_id}">Ler aqui</a>' in mine
    assert "danificado" not in mine
    # A state, not an interruption shouted per card.
    assert 'role="alert">' not in page


def test_the_showcase_names_the_damage_and_points_at_the_shelf():
    node, _whole, _hurt_rec, _far = _mixed_shelf()
    page = Reader(node).vitrine_page().decode()
    assert "1 obra desta prateleira está danificada neste disco" \
        in page
    assert '<a href="/shelf">Veja ela na prateleira</a>' in page


def test_search_and_a_running_network_keep_the_damaged_card_honest():
    node, _whole, hurt, _far = _mixed_shelf()
    reader = Reader(node)
    reader.network.running = True  # the old card offered a download
    page = reader.search("Meu Diario").decode()
    assert "danificado neste disco" in page
    assert "disponível na rede — baixe para ler" not in page
    assert "a cópia ainda não está aqui" not in page
    assert ">Baixar</a>" not in page
    assert f'href="/work/{hurt.work_id}">Ver o caminho de volta</a>' \
        in page


def test_a_healthy_shelf_says_nothing_about_damage():
    node = Node(name="damage-healthy")
    _book(node, "Livro Sao Aqui")
    reader = Reader(node)
    for page in (reader.home().decode(),
                 reader.vitrine_page().decode()):
        assert "danificad" not in page


def test_two_damaged_books_count_in_the_plural():
    node = Node(name="damage-two")
    for title in ("Diario Um", "Diario Dois"):
        _hurt(node, _book(node, title))
    page = Reader(node).home().decode()
    assert "2 obras desta prateleira estão danificadas neste " \
           "disco" in page
    assert "Elas estiveram aqui inteiras" in page
    assert _section(page, "Danificados neste disco")[0] == "2"


def test_the_reading_card_carries_the_seal_not_a_promise():
    node, _whole, hurt, _far = _mixed_shelf()
    reader = Reader(node)
    reader.reading.set(hurt.work_id, "reading", 40)
    page = reader.home().decode()
    assert "40% lido" in page
    assert "a ficha dele diz o caminho de volta" in page
    assert "Continuar de onde você parou" not in page


def test_a_half_word_zero_names_the_whole_word_rule():
    node = Node(name="damage-half-word")
    record = _book(node, "Romance",
                   "Capitú olhava o mar. Capitú sorria.\n")
    page = Reader(node).read_page(record.work_id,
                                  find="Capit").decode()
    assert "A busca é por palavra inteira" in page
    assert "o começo de uma palavra não acha nada" in page
    # The whole word still finds, with no lecture attached.
    page = Reader(node).read_page(record.work_id,
                                  find="Capitú").decode()
    assert "2 ocorrências neste livro." in page
    assert "o começo de uma palavra não acha nada" not in page


def test_the_occurrence_bar_keeps_its_partial_qualification():
    _node, reader, record = book_shelf(
        partial_epub(), fmt="epub", title="Livro Parcial")
    page = reader.read_page(record.work_id, find="agulha",
                            passage=1).decode()
    bar = re.search(r'<nav class="occurrence-nav".*?</nav>',
                    page, re.S).group(0)
    assert "Ocorrência 1 de 1 no texto que o LIV consegue " \
           "mostrar" in bar


def _damage_report(record):
    return SimpleNamespace(
        damaged_works=[DamagedWork(
            work_id=record.work_id, title=record.title,
            corrupt_chunks=1, missing_chunks=0, total_chunks=1)],
        damaged_works_total=1, unreferenced_corrupt_chunks=0)


def test_the_copy_warning_saves_what_memory_still_holds_whole():
    # Disk hurt while the app is open: the report names the rot,
    # the copy in memory still verifies against its fingerprint.
    node = Node(name="damage-memory")
    record = _book(node, "Meu Diario")
    reader = Reader(node)
    page = reader.backup_damage_page(
        _damage_report(record), "liv-backup.zip").decode()
    assert "Não feche o LIV ainda" in page
    assert "ainda inteiras na cópia aberta agora" in page
    assert f'href="/download/{record.work_id}"' in page
    assert "baixe a cópia verificada agora" in page
    # And the download really is the exact verified book.
    data, _kind, _name = reader.download(record.work_id)
    assert data == node.get_work(record.work_id)
    # Damage already in memory too: no rescue is promised.
    _hurt(node, record)
    page = reader.backup_damage_page(
        _damage_report(record), "liv-backup.zip").decode()
    assert "Não feche o LIV ainda" not in page
    assert f'href="/download/{record.work_id}"' not in page


def test_a_damaged_article_is_sealed_in_its_tab_not_pointed_wrong():
    node = Node(name="damage-article")
    record = node.add_work(
        ("# Sobre a prova\n\nTexto dela. " * 500).encode(),
        Identity.generate(), title="Artigo Dela",
        author="Ana Autora", format="md", language="pt",
        license="Public domain", kind="legal")
    _hurt(node, record)
    reader = Reader(node)
    vitrine = reader.vitrine_page().decode()
    assert "1 obra desta prateleira está danificada" in vitrine
    assert "inclusive o de um artigo na aba dele" in vitrine
    tab = reader.home(kind="legal").decode()
    assert "Artigo Dela" in tab and "danificado neste disco" in tab
    assert "aguardando uma fonte" not in tab
