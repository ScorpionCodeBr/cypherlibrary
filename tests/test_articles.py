"""Interactive article library: kinds, tabs, comments, author inbox.

An article is a work whose signed catalog record declares a kind
(opinion, legal, academic). Comments are the signed notes that
already replicated; the author inbox is the local key's articles
plus other keys' notes on them. Propagation is ordinary gossip:
the catalog record travels first, the text downloads from whoever
holds it, and a reader who replicated becomes a new source.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.reader import Reader
from cypherlibrary.search import SearchFilters

@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


ARTICLE = "# Sobre a prova\n\nTexto do artigo jurídico.\n".encode()
BOOK = "Capítulo um.\n".encode()


def _shelf_with_article(kind="legal"):
    node = Node(name="author-shelf")
    author = Identity.generate()
    record = node.add_work(
        ARTICLE, author, title="Sobre a prova", author="Autora",
        language="pt", license="CC BY 4.0", format="md", kind=kind)
    return node, author, record


def test_article_kind_is_signed_and_validated():
    node, author, record = _shelf_with_article()
    assert record.kind == "legal"
    assert record.is_article
    assert record.verify()
    # Tampering with the kind breaks the signature.
    forged = CatalogRecord.from_dict(record.to_dict())
    forged.kind = "opinion"
    assert not forged.verify()
    # Unknown kinds are refused at ingest validation.
    bogus = CatalogRecord.from_dict(record.to_dict())
    bogus.kind = "propaganda"
    assert not bogus.validate()
    with pytest.raises(ValueError):
        node.add_work(b"x", author, title="X", format="md",
                      kind="propaganda")


def test_book_record_payload_unchanged_by_kinds():
    """Records signed before kinds existed still verify: a book
    record omits the field from its signed payload."""
    node = Node(name="books")
    curator = Identity.generate()
    record = node.add_work(BOOK, curator, title="Livro",
                           format="txt")
    assert record.kind == ""
    assert "kind" not in record.unsigned_payload()
    assert record.verify()
    # A pre-kind record dict (no kind key at all) verifies too.
    legacy = record.to_dict()
    legacy.pop("kind", None)
    legacy.pop("record_id", None)
    assert CatalogRecord.from_dict(legacy).verify()


def test_kind_filter_separates_books_and_articles():
    node, author, article = _shelf_with_article("opinion")
    book = node.add_work(BOOK, author, title="Livro de prova",
                         format="txt")
    legal = node.add_work(b"# Legal\n", author, title="Prova legal",
                          format="md", kind="legal")
    def titles(kinds):
        return {r.title for r in node.search(
            "prova", filters=SearchFilters(kinds=kinds))}
    assert titles(("book",)) == {"Livro de prova"}
    assert titles(("opinion",)) == {"Sobre a prova"}
    assert titles(("legal",)) == {"Prova legal"}
    assert titles(("article",)) == {"Sobre a prova", "Prova legal"}
    with pytest.raises(ValueError):
        SearchFilters(kinds=("bogus",))


def test_tabs_list_only_their_kind_with_counts():
    node, author, article = _shelf_with_article("legal")
    node.add_work(BOOK, author, title="Um livro", format="txt")
    reader = Reader(node)
    books = reader.home().decode()
    assert "Livros" in books and "Artigos jurídicos" in books
    assert "Artigos de opinião" in books
    assert "Artigos acadêmicos" in books
    assert "Um livro" in books
    assert "Sobre a prova" not in books
    legal = reader.home(kind="legal").decode()
    assert "Sobre a prova" in legal
    assert "Um livro" not in legal
    assert 'class="active"' in legal
    assert "aguardando uma fonte" in legal or \
        "na sua prateleira" in legal
    opinion = reader.home(kind="opinion").decode()
    assert "Sobre a prova" not in opinion
    assert "Escreva o primeiro" in opinion


def test_write_page_offers_kinds_and_publish_declares_it():
    node = Node(name="writer")
    reader = Reader(node)
    page = reader.write_page().decode()
    assert "O que você vai publicar?" in page
    assert "Artigo jurídico" in page
    work_id, already = reader.publish_text({
        "title": "Minha opinião", "author": "Autora de Prova", "language": "pt",
        "kind": "opinion", "license_choice": "CC BY 4.0",
        "license_custom": "", "tags": "", "edition_of": "",
        "text": "Texto de opinião."})
    assert not already
    record = node.records_for(work_id)[0]
    assert record.kind == "opinion" and record.verify()
    with pytest.raises(ValueError):
        reader.publish_text({
            "title": "X", "kind": "bogus", "text": "texto",
            "license_choice": "", "license_custom": ""})


def test_article_page_has_comment_box_and_availability():
    node, author, record = _shelf_with_article()
    reader = Reader(node)
    page = reader.work_page(record.work_id).decode()
    assert "Artigo jurídico" in page
    assert "disponível agora" in page
    assert "<h2>Comentários</h2>" in page
    assert "Deixe um comentário" in page
    assert "Assinar e publicar o comentário" in page
    assert "Meus artigos" in page  # nav


def test_author_inbox_shows_comments_and_block_hides():
    node, author, record = _shelf_with_article()
    reader = Reader(node)
    # The reader's own key is the shelf curator identity; publish
    # as that identity so the inbox is this reader's.
    identity = reader._curator_identity()
    mine, _ = reader.publish_text({
        "title": "Meu artigo acadêmico", "author": "Autora de Prova",
        "language": "pt", "kind": "academic",
        "license_choice": "CC BY 4.0", "license_custom": "",
        "tags": "", "edition_of": "", "text": "Texto acadêmico."})
    critic = Identity.generate()
    node.publish_note(critic, mine, "Comentário do leitor.")
    node.publish_note(identity, mine, "Nota minha, não é caixa.")
    inbox = reader.my_articles_page().decode()
    assert "Comentários nos meus artigos" in inbox
    assert "Comentário do leitor." in inbox
    assert "Nota minha, não é caixa." not in inbox
    assert "Meu artigo acadêmico" in inbox
    # The card counts both comments, so the line reconciles it
    # instead of standing beside it as a second, smaller truth.
    assert "2 comentários no total: 1 de leitores, 1 seu." in inbox
    # Local moderation: blocking the commenter hides them here.
    node.block_curator(critic.public_key_hex)
    inbox = reader.my_articles_page().decode()
    assert "Comentário do leitor." not in inbox
    assert node.notes_for(mine) == [
        n for n in node.notes_for(mine)
        if n.curator == identity.public_key_hex]


def test_article_and_comment_propagate_a_b_c_author_offline():
    """A publishes, B syncs and comments, C syncs only from B;
    A goes offline and C still reads the article from B, and the
    comment reaches A's inbox when A meets B again."""
    a = Node(name="a-author")
    author = Identity.generate()
    record = a.add_work(
        ARTICLE, author, title="Sobre a prova", author="Autora",
        language="pt", license="CC BY 4.0", format="md",
        kind="legal")
    b = Node(name="b-reader")
    b.sync_from(a)
    assert b.records_for(record.work_id)[0].kind == "legal"
    assert b.has_work(record.work_id)
    critic = Identity.generate()
    b.publish_note(critic, record.work_id, "Li e comentei.")
    # C never meets A: catalog, text, and comment all come via B.
    c = Node(name="c-late")
    c.sync_from(b)
    assert c.records_for(record.work_id)[0].is_article
    assert c.has_work(record.work_id)
    assert c.get_work(record.work_id) == ARTICLE
    assert [n.text for n in c.notes_for(record.work_id)] == [
        "Li e comentei."]
    # A offline: C's copy is complete without A (proven above by
    # construction -- C only ever synced from B). The comment
    # reaches the author's inbox when A meets B again.
    assert a.notes_on_articles_by(author.public_key_hex) == []
    a.sync_from(b)
    inbox = a.notes_on_articles_by(author.public_key_hex)
    assert [n.text for n in inbox] == ["Li e comentei."]
    assert [r.title for r in
            a.articles_by(author.public_key_hex)] == ["Sobre a prova"]


def test_like_one_per_key_unlike_and_relevance():
    node, author, record = _shelf_with_article()
    other = node.add_work(b"# Outro\n", author, title="Outro artigo",
                          format="md", kind="legal")
    fan, critic = Identity.generate(), Identity.generate()
    node.publish_like(fan, record.work_id)
    node.publish_like(fan, record.work_id)  # same key, still one
    node.publish_like(critic, record.work_id)
    node.publish_note(critic, record.work_id, "Bom artigo.")
    assert node.likers_for(record.work_id) == {
        fan.public_key_hex, critic.public_key_hex}
    assert node.comment_count(record.work_id) == 1
    # Likes never appear as comments.
    assert [n.text for n in node.notes_for(record.work_id)] == [
        "Bom artigo."]
    assert node.article_relevance(record) > \
        node.article_relevance(other)
    node.publish_like(fan, record.work_id, liked=False)
    assert node.likers_for(record.work_id) == {
        critic.public_key_hex}
    # Followed curators weigh more in this reader's ranking.
    node.follow_curator(critic.public_key_hex)
    assert node.article_relevance(record) >= 2.9
    # Portal card: headline link, counters visible.
    reader = Reader(node)
    tab = reader.home(kind="legal").decode()
    assert "Sobre a prova" in tab
    assert "curtidas" in tab and "comentários" in tab
    assert "Mais relevantes" in tab and "Mais recentes" in tab
    assert "não há ranking global" in tab.lower() or \
        "Não há ranking global" in tab
    page = reader.work_page(record.work_id).decode()
    assert "Curtir este artigo" in page


def test_like_and_comment_change_highlight_via_intermediary():
    a = Node(name="a2")
    author = Identity.generate()
    quiet = a.add_work(b"# Quieto\n", author, title="Artigo quieto",
                       format="md", kind="legal")
    loved = a.add_work(ARTICLE, author, title="Artigo amado",
                       format="md", kind="legal")
    b = Node(name="b2")
    b.sync_from(a)
    for _ in range(3):
        b.publish_like(Identity.generate(), loved.work_id)
    b.publish_note(Identity.generate(), loved.work_id, "Excelente.")
    c = Node(name="c2")  # only ever meets B
    c.sync_from(b)
    assert len(c.likers_for(loved.work_id)) == 3
    assert c.comment_count(loved.work_id) == 1
    reader = Reader(c)
    tab = reader.home(kind="legal").decode()
    assert tab.index("Artigo amado") < tab.index("Artigo quieto")
