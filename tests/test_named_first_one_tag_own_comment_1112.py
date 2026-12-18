"""Three small dishonesties, closed without rewriting a record.

Hidden clients, 2026-12-18, on the exact published artifact: a
photo or a program sent with no title first heard "give the work a
title", and only after inventing one was it told the file is not a
book; the tag suggestions offered "coleção inicial" and
"coleção-inicial" side by side, two tags for the one starter
collection LIV itself signed two ways; and a comment on your own
article still weighed 2 in relevance, although your own like had
just stopped counting.

Now the file is named first, and the confirmation asks for the
missing words only from whoever keeps it, with the file still
kept; the one signed duplicate shows once, a curator's own tags
never folded together; and a signer's comment shows and counts as
a comment without lifting the article.  No signed record or note
is rewritten anywhere here.
"""

import re
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.i18n import display_tag, display_tags
from cypherlibrary.reader import Reader, _tag_suggestions
from cypherlibrary.search import SearchFilters
from cypherlibrary.work import work_id_for
from test_reader_upload import post_add, request, token_from

EXE = b"MZ\x90\x00" + bytes(500)
PHOTO = b"\xff\xd8\xff\xe0" + bytes(200)


@pytest.fixture(autouse=True)
def _no_language_pin(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="named-first", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    yield node, base
    server.shutdown()


def _pending(page):
    match = re.search(r'name="pending" value="([A-Za-z0-9_-]+)"', page)
    assert match
    return match.group(1)


def _confirm(base, token, name, **extra):
    fields = {"token": token, "pending": name,
              "confirm_non_book": "1", **extra}
    return request(
        base, "POST", "/add/confirm",
        body=urllib.parse.urlencode(fields).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"})


def test_a_non_book_is_named_before_a_title_is_demanded(shelf):
    node, base = shelf
    token, _ = token_from(base)
    for filename, data, words in (
            ("livro.exe", EXE, "parece um programa"),
            ("foto.jpg", PHOTO, "não é um formato conhecido")):
        # Nothing typed at all: the file, not the blank form, is
        # what is wrong, and the file is what gets named.
        status, _, body = post_add(
            base, {"token": token}, filename, data)
        page = body.decode()
        assert status == 200, filename
        assert "Isto não é um formato de livro" in page
        assert words in page and filename in page
        assert "dê um título à obra" not in page
        assert "Nada foi adicionado ainda" in page
        # Whoever picked the wrong file owes the page nothing;
        # whoever keeps it is asked here, file already kept.
        assert "Só se você guardar" in page
        assert "não deve nada a esta página" in page
        assert 'name="title"' in page and 'name="license"' in page
    assert not node.records


def test_keeping_it_asks_the_missing_words_without_losing_it(shelf):
    node, base = shelf
    token, _ = token_from(base)
    status, _, body = post_add(
        base, {"token": token, "author": "Uma Autora"},
        "livro.exe", EXE)
    assert status == 200
    name = _pending(body.decode())
    # Confirming still incomplete refuses on this page and the
    # one-time name is NOT claimed: the file is still kept.
    status, _, body = _confirm(base, token, name, title="Guardado")
    page = body.decode()
    assert status == 400
    assert "o arquivo continua guardado aqui" in page
    assert "Guardado" in page  # what was typed was not thrown away
    assert 'name="license"' in page and 'name="title"' not in page
    assert not node.records
    # The same kept file, now whole, enters once -- and a title
    # sent again from here never overwrites the one already given.
    status, headers, _ = _confirm(
        base, token, name, title="Outro Título",
        license="Trabalho meu, declarado")
    assert status == 303
    record = node.records_for(work_id_for(EXE))[0]
    assert record.title == "Guardado"
    assert record.author == "Uma Autora"
    assert record.license == "Trabalho meu, declarado"
    assert record.format == "exe"
    # The exact duplicate still signs nothing and asks nothing,
    # title or no title.
    status, headers, _ = post_add(
        base, {"token": token}, "livro.exe", EXE)
    assert status == 303 and headers["Location"].endswith("?already=1")
    assert len(node.records_for(work_id_for(EXE))) == 1


def test_a_book_with_no_title_still_hears_about_the_title(shelf):
    node, base = shelf
    token, _ = token_from(base)
    status, _, body = post_add(
        base, {"token": token}, "livro.txt",
        "Um livro comum, com palavras.\n".encode())
    assert status == 400
    assert "dê um título à obra" in body.decode()
    # A false readable claim is still refused outright, untitled
    # or not -- never offered a confirmation.
    status, _, body = post_add(
        base, {"token": token}, "livro.epub", EXE)
    assert status == 400
    assert "guardar mesmo assim" not in body.decode()
    assert not node.records


def _tagged_shelf():
    node = Node(name="tags")
    who = Identity.generate()
    starter = node.add_work(
        b"classico\n", who, title="Clássico da coleção",
        format="txt", license="Public domain",
        tags=["classic", "public-domain", "starter-commons"])
    written = node.add_work(
        b"guia\n", who, title="Guia da coleção", format="txt",
        license="CC0 1.0",
        tags=["preservação", "bibliotecas", "coleção-inicial"])
    own = node.add_work(
        b"meu\n", who, title="Livro meu", format="txt",
        license="CC BY 4.0",
        tags=["história-local", "história local", "coleção pessoal"])
    return node, starter, written, own


def test_the_starter_collection_is_one_tag_on_screen():
    node, starter, written, own = _tagged_shelf()
    suggestions = _tag_suggestions(node, "pt-BR")
    assert suggestions.count("coleção inicial") == 1
    assert "coleção-inicial" not in suggestions
    assert "starter-commons" not in suggestions
    # A curator's own tags are never folded together by this: the
    # hyphen and the space they wrote are two tags on screen.
    assert "história-local" in suggestions
    assert "história local" in suggestions
    assert "coleção pessoal" in suggestions
    # One record carrying both signed spellings shows it once.
    assert display_tags(
        "pt-BR", ["starter-commons", "coleção-inicial", "guia"]
    ) == "coleção inicial, guia"
    assert display_tag("pt-BR", "história-local") == "história-local"
    assert display_tag("en", "coleção-inicial") == "coleção-inicial"
    # The signed records are exactly as signed.
    assert "starter-commons" in node.records_for(
        starter.work_id)[0].tags
    assert "coleção-inicial" in node.records_for(
        written.work_id)[0].tags
    # The record page shows one tag and keeps the signed spelling
    # in its details, so presentation never hides the record.
    page = Reader(node).work_page(written.work_id).decode()
    assert "coleção inicial" in page
    assert "coleção-inicial" in page  # the signed tags, in detail


def test_either_spelling_filters_to_the_whole_collection():
    node, starter, written, own = _tagged_shelf()
    for value in ("coleção inicial", "coleção-inicial",
                  "starter-commons"):
        found = {r.work_id for r in node.records.values()
                 if SearchFilters(tags=(value,)).matches(r)}
        if value == "starter-commons":
            # The hidden signed code names only the records that
            # carry it; the words a person sees name them all.
            assert found == {starter.work_id}
        else:
            assert found == {starter.work_id, written.work_id}, value


def test_your_own_comment_shows_but_never_lifts_you():
    node = Node(name="relevance")
    author, reader_key = Identity.generate(), Identity.generate()
    mine = node.add_work(
        b"# Meu\n", author, title="Artigo meu", format="md",
        kind="opinion", license="CC BY 4.0")
    other = node.add_work(
        b"# Outro\n", author, title="Artigo lido", format="md",
        kind="opinion", license="CC BY 4.0")
    now = max(mine.created_at, other.created_at)
    mine.created_at = other.created_at = now  # same age, exact sums
    for words in ("Um adendo meu.", "E mais um.", "E um terceiro."):
        node.publish_note(author, mine.work_id, words)
    # Untouched and counted as comments a person reads...
    assert node.comment_count(mine.work_id) == 3
    assert {n.text for n in node.notes_for(mine.work_id)} == {
        "Um adendo meu.", "E mais um.", "E um terceiro."}
    # ...but no relevance at all, followed or not.
    assert node.article_relevance(mine, now=now) == 0.0
    node.follow_curator(author.public_key_hex)
    assert node.article_relevance(mine, now=now) == 0.0
    # One reader's comment outweighs three of the signer's.
    node.publish_note(reader_key, other.work_id, "Li e gostei.")
    assert node.article_relevance(other, now=now) > 0
    assert node.article_relevance(other, now=now) > \
        node.article_relevance(mine, now=now)
    # A reader commenting on the first article lifts it by the
    # reader's weight alone; the signer's three add nothing.
    node.publish_note(reader_key, mine.work_id, "Também li este.")
    assert node.article_relevance(mine, now=now) == pytest.approx(
        node.article_relevance(other, now=now))
    assert node.comment_count(mine.work_id) == 4


def test_the_limit_is_said_where_the_order_is_explained():
    node = Node(name="said")
    author = Identity.generate()
    node.add_work(b"# Um\n", author, title="Artigo", format="md",
                  kind="opinion", license="CC BY 4.0")
    page = Reader(node).home(kind="opinion").decode()
    assert "não levanta o artigo aqui" in page
    assert "uma segunda chave é uma estranha" in page
