"""Your own key says "you", and a repeated chapter says where.

Reproduced by hidden clients on the exact published 0.17.0: all
38 starter cards said "catalogued by curator-<hash>", and that
curator's page admitted it was the reader's own shelf -- the
starter works are signed with this shelf's key, editions the
one-click reader never checked, and no screen said so before
the click. The same round asked a two-volume edition for
chapter III and got three links all called "III" (one real
edition states III twice in one section and once in the next),
with the same bare numeral in the chapter selector and in
"you stopped at".

Interface honesty only: the signing model itself is unchanged
here. A unique chapter label still reads exactly as the
edition stated it, and no anchor, percent, or chapter a
question finds moves.
"""

import re

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader, _chapter_display_labels

from test_epub_links import chapter, make_book


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def shelf():
    node = Node(name="own-key")
    reader = Reader(node)
    own = reader._curator_identity()
    other = Identity.generate()
    mine = node.add_work(
        b"um livro meu", own, title="Livro Da Minha Chave",
        author="Ana Autora", format="txt",
        license="Public domain")
    theirs = node.add_work(
        b"um livro de outra pessoa", other,
        title="Livro De Outra Chave", author="Beto Autor",
        format="txt", license="Public domain")
    return reader, own, other, mine, theirs


def test_cards_and_record_name_you_not_your_hash():
    reader, own, other, mine, theirs = shelf()
    home = reader.home().decode()
    assert "catalogado por " in home
    assert "você (esta prateleira)" in home
    # The raw pseudonym of this shelf stands nowhere on a card;
    # the other curator keeps theirs, the only name they have.
    assert own.pseudonym not in home
    assert other.pseudonym in home
    # The link still leads to the curator page, where the full
    # key stands.
    assert f'href="/curator/{own.public_key_hex}"' in home
    work = reader.work_page(mine.work_id).decode()
    assert "você (esta prateleira)" in work
    assert own.pseudonym not in work
    other_work = reader.work_page(theirs.work_id).decode()
    assert other.pseudonym in other_work
    assert "você (esta prateleira)" not in other_work


def test_collections_name_you_not_your_hash():
    reader, own, other, mine, theirs = shelf()
    node = reader.node
    own_list = node.publish_collection(
        own, "Minha Lista", [mine.work_id])
    node.publish_collection(other, "Lista Alheia",
                            [theirs.work_id])
    page = reader.collections_page().decode()
    assert "você (esta prateleira)" in page
    assert own.pseudonym not in page
    assert other.pseudonym in page
    one = reader.collection_page(own_list.collection_id).decode()
    assert "você (esta prateleira)" in one
    assert own.pseudonym not in one


def test_your_own_note_says_you_too():
    reader, own, _other, _mine, theirs = shelf()
    reader.add_note(theirs.work_id,
                    {"text": "Gostei muito deste livro."})
    work = reader.work_page(theirs.work_id).decode()
    assert "Gostei muito deste livro." in work
    assert "você (esta prateleira)" in work
    assert own.pseudonym not in work


def test_a_shelf_with_no_key_names_nobody_you():
    node = Node(name="no-key")
    stranger = Identity.generate()
    node.add_work(b"livro", stranger, title="Livro Alheio",
                  author="Ana Autora", format="txt",
                  license="Public domain")
    page = Reader(node).home().decode()
    assert stranger.pseudonym in page
    assert "você (esta prateleira)" not in page


def test_the_starter_button_says_whose_key_signs():
    reader = Reader(Node(name="empty"))
    for page in (reader.home().decode(),
                 reader.help_page().decode()):
        assert "assina os registros delas com a chave " \
            "desta prateleira" in page
        assert "não tendo conferido estas edições " \
            "pessoalmente" in page
        assert "catalogado por você (esta prateleira)" in page
        assert "Nada sai deste computador" in page
        # One warning only before the click, in practical
        # words (hidden clients on 0.42.26): the sentence that
        # says what changes for the reader stands before the
        # button; the full detail stands once, folded, after it.
        assert page.index("as fichas dirão que foi você") \
            < page.index("Colocar as obras iniciais na prateleira")
        assert page.count("Um detalhe honesto") == 1
        assert page.index("Colocar as obras iniciais na "
                          "prateleira") < page.index(
                              "Um detalhe honesto")
    # The showcase door stocks that one book (0.42.30), and
    # says so too, in the same practical words.
    home = reader.vitrine_page().decode()
    assert "só este livro é colocado na sua prateleira — " \
        "assinado com a chave da própria prateleira" in home


def test_the_honest_words_exist_in_english_too(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "en")
    reader, own, _other, mine, _theirs = shelf()
    work = reader.work_page(mine.work_id).decode()
    assert "you (this shelf)" in work
    assert own.pseudonym not in work
    empty = Reader(Node(name="empty-en")).home().decode()
    assert "signs their catalog records with this shelf's " \
        "own key" in empty
    assert "you did not check these editions yourself" in empty


# The real index labels of the two bundled editions the hidden
# clients caught, in order (anchors and offsets are the index's
# own shape; only the words matter here).
MAIAS = [
    "EÇA DE QUEIROZ", "EPISODIOS DA VIDA ROMANTICA",
    "VOLUME I — PORTO",
    "Livraria Internacional de Ernesto Chardron CASA EDITORA "
    "LUGAN & GENELIOUX, Successores 1888",
    "OBRAS DO MESMO AUCTOR", "VOLUME I", "I", "II", "III", "IV",
    "V", "VI", "VII", "VIII", "IX", "X",
    "FIM DO PRIMEIRO VOLUME", "EÇA DE QUEIROZ",
    "EPISODIOS DA VIDA ROMANTICA", "VOLUME II — PORTO",
    "Livraria Internacional de Ernesto Chardron CASA EDITORA "
    "LUGAN & GENELIOUX, Successores 1888",
    "VOLUME II", "I", "II", "III", "IV", "V", "VI", "VII",
    "VIII", "FIM DO SEGUNDO VOLUME", "Lista de erros corrigidos",
]
FRADIQUE = [
    "Obras do mesmo auctor:", "Eça de Queiroz",
    "A CORRESPONDENCIA", "DE", "FRADIQUE MENDES",
    "PORTO LIVRARIA CHARDRON De Lello & Irmão, editores 1900",
    "FRADIQUE MENDES (MEMORIAS E NOTAS)", "I", "II", "III", "III",
    "IV", "V", "VI", "VII", "AS CARTAS", "I", "II", "III", "IV",
    "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII",
    "XIV", "XV", "XVI",
]


def named(labels, language="pt-BR"):
    entries = [(f"titulo-{n}", label, n * 100)
               for n, label in enumerate(labels, 1)]
    shown = _chapter_display_labels(entries, language)
    return [shown[f"titulo-{n}"]
            for n in range(1, len(labels) + 1)]


def test_the_real_two_volume_index_tells_its_chapters_apart():
    shown = named(MAIAS)
    assert shown[8] == "VOLUME I · III"
    assert shown[24] == "VOLUME II · III"
    assert shown[11] == "VOLUME I · VI"
    assert shown[27] == "VOLUME II · VI"
    # Unique labels are the edition's words alone, and a
    # repeated title page is never dressed in the previous
    # volume's name -- position, honestly, is all it gains.
    assert shown[15] == "X"
    assert shown[31] == "Lista de erros corrigidos"
    assert shown[0] == "EÇA DE QUEIROZ (1 de 2 com esse nome)"
    assert shown[17] == "EÇA DE QUEIROZ (2 de 2 com esse nome)"
    assert len(set(shown)) == len(shown)


def test_the_real_repeated_numeral_keeps_its_section_and_place():
    shown = named(FRADIQUE)
    assert shown[9] == ("FRADIQUE MENDES (MEMORIAS E NOTAS) · III "
                        "(1 de 2 com esse nome)")
    assert shown[10] == ("FRADIQUE MENDES (MEMORIAS E NOTAS) · III "
                         "(2 de 2 com esse nome)")
    assert shown[18] == "AS CARTAS · III"
    assert shown[31] == "XVI"
    assert len(set(shown)) == len(shown)
    english = named(FRADIQUE, "en")
    assert english[10].endswith("(2 of 2 with this name)")


def test_an_index_with_no_repeats_is_untouched():
    labels = ["AO LEITOR", "CAPITULO I — Obito do autor",
              "CAPITULO CXXIX — Sem remorsos", "FIM"]
    assert named(labels) == labels


def two_volume_book():
    body = ""
    for tag, words in (
            ("h2", "VOLUME I"), ("h3", "I"), ("h3", "III"),
            ("h3", "III"), ("h2", "VOLUME II"), ("h3", "III"),
            ("h3", "VI"), ("h3", "IX")):
        body += (f"<{tag}>{words}</{tag}><p>Texto de {words} "
                 "com palavras bastantes para ser corpo.</p>")
    data = make_book([("c1", "cap1.xhtml",
                       chapter("Livro", body))])
    node = Node(name="two-volumes")
    record = node.add_work(
        data, Identity.generate(),
        title="Livro em Dois Volumes", author="Ana Autora",
        format="epub", license="Public domain")
    return Reader(node), record


def test_the_choice_selector_and_saved_place_carry_the_context():
    reader, record = two_volume_book()
    anchor, page = reader.chapter_jump(record.work_id, "III")
    assert anchor is None
    choice = page.decode()
    links = re.findall(r'<li><a href="[^"]+#(titulo-\d+)">'
                       r"([^<]+)</a></li>", choice)
    assert links == [
        ("titulo-3", "VOLUME I · III (1 de 2 com esse nome)"),
        ("titulo-4", "VOLUME I · III (2 de 2 com esse nome)"),
        ("titulo-6", "VOLUME II · III"),
    ]
    # A unique chapter is still one jump, to the same anchor.
    assert reader.chapter_jump(record.work_id, "IX")[0] \
        == "titulo-8"
    reading = reader.read_page(record.work_id).decode()
    options = re.findall(r"<option [^>]*>([^<]+)</option>",
                         reading)
    assert "VOLUME II · III" in options
    assert "VOLUME I · III (2 de 2 com esse nome)" in options
    assert "IX" in options
    # The book index itself carries the same naming (hidden
    # clients on 0.19.0 measured bare numerals there, against
    # the site's promise); unique labels stay the edition's.
    index = reading[reading.index('class="book-index"'):]
    index = index[:index.index("</details>")]
    assert ">III</a>" not in index
    assert "VOLUME II · III" in index
    assert ">IX</a>" in index
    entry = reader.mark_chapter(record.work_id, "titulo-6")
    assert entry.place_label == "VOLUME II · III"
    page = reader.read_page(record.work_id).decode()
    assert "Continuar de onde você parou: VOLUME II · III" in page
    home = reader.home().decode()
    assert "Você parou em: VOLUME II · III" in home
