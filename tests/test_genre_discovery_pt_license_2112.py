"""Discovering a book without its exact title, and rights in
Portuguese on every record (hidden clients, 2026-12-18, P1+P4).

Measured on the published 0.32.0 shelf: the 44 classics all
carried the same three tags, so romance/poesia/teatro/
escravidão/sertão/Lisboa/Rio de Janeiro found nothing, ficção
answered with the one short story in English, the author field
had no suggestions, no genre was visible anywhere -- and six
classics showed their license in long English on the main
record.  These tests hold the doors open by title, not by
count alone: the right books, and not the wrong ones.
"""

import hashlib

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary import starter as starter_module
from cypherlibrary.channel import ChannelBook, download_book
from cypherlibrary.classics import CLASSIC_SOURCES
from cypherlibrary.curated_tags import (
    GENRE_TAGS, curated_tags, curated_titles)
from cypherlibrary.i18n import known_license
from cypherlibrary.reader import _search_form, _shelf_vocabulary
from cypherlibrary.search import SearchFilters, search_records
from cypherlibrary.starter import StarterWork, _starter_works


@pytest.fixture(scope="module")
def shelf():
    """The starter records as stocking signs them, over stand-in
    bytes: the words are the real ones, no book is decoded."""
    node = Node()
    identity = Identity.generate()
    for work in _starter_works():
        node.add_work(
            ("stand-in bytes " + work.title).encode("utf-8"),
            identity, title=work.title,
            author=work.record_author, language=work.language,
            format=work.format, year=work.year or None,
            license=work.record_license,
            provenance=work.record_provenance,
            tags=list(work.tags))
    return node


def titles(node, query, **kwargs):
    return [record.title for record in search_records(
        list(node.records.values()), query, limit=1000, **kwargs)]


# -- the curation census -----------------------------------------

def test_every_curated_classic_is_tagged_and_nothing_else_is():
    sources = {source.title: source.author
               for source in CLASSIC_SOURCES}
    assert curated_titles() == frozenset(sources)
    for title, author in sources.items():
        tags = curated_tags(title, author)
        assert tags, title
        assert len(set(tags)) == len(tags), title
        # A genre a reader can browse, on every classic.
        assert set(tags) & set(GENRE_TAGS), title
        # Another hand's same-titled work inherits nothing.
        assert curated_tags(title, "Someone Else") == ()
    assert curated_tags("A Book Nobody Curated") == ()


def test_starter_tags_never_duplicate(shelf):
    for record in shelf.records.values():
        assert len(set(record.tags)) == len(record.tags), \
            record.title


# -- discovery, by the right titles ------------------------------

def test_romance_finds_the_novels_not_the_rest(shelf):
    found = set(titles(shelf, "romance"))
    assert {"Dom Casmurro", "Iracema", "Os Maias", "O Cortiço",
            "A Escrava Isaura", "Inocência", "O Guarani — volume 1",
            "Uma Família Inglesa", "A Capital Federal"} <= found
    # Not a novel, however famous: poetry, plays, stories, the
    # autobiography whose title almost says it, the chronicles.
    assert not found & {
        "Cantos", "Marilia de Dirceo", "Os Sonetos Completos",
        "Papéis Avulsos", "Histórias sem Data", "Contos",
        "Como e porque sou romancista", "Prosas Bárbaras",
        "A Morgadinha de Val-D'Amores / Entre a Flauta e a Viola",
        "O Mandarim", "Era uma vez..."}


def test_poesia_teatro_conto_exactly(shelf):
    assert set(titles(shelf, "poesia")) == {
        "Cantos", "Marilia de Dirceo", "Os Sonetos Completos"}
    assert set(titles(shelf, "teatro")) == {
        "A Morgadinha de Val-D'Amores / Entre a Flauta e a Viola",
        "Relíquias de Casa Velha"}
    conto = set(titles(shelf, "conto"))
    # The story collections the old shelf could not show, plus
    # the fairy tale and the English story that used to be
    # nearly the whole answer.
    assert conto == {
        "Contos", "Papéis Avulsos", "Histórias sem Data",
        "Mistério do Natal", "Relíquias de Casa Velha",
        "Era uma vez...", "The Shelf at the End of the Street"}


def test_subjects_and_places_are_the_established_ones(shelf):
    assert set(titles(shelf, "escravidão")) == {
        "A Escrava Isaura", "Relíquias de Casa Velha",
        "Minha Formação"}
    assert set(titles(shelf, "sertão")) == {"Inocência"}
    assert set(titles(shelf, "indianismo")) == {
        "Iracema", "Ubirajara", "Cantos",
        "O Guarani — volume 1", "O Guarani — volume 2"}
    assert set(titles(shelf, "Lisboa")) == {
        "Os Maias", "O Primo Basílio", "O Mandarim",
        "A Queda dum Anjo"}
    assert titles(shelf, "ciúme") == ["Dom Casmurro"]
    rio = set(titles(shelf, "Rio de Janeiro"))
    assert {"Dom Casmurro", "O Cortiço", "A Capital Federal",
            "Memórias Póstumas de Brás Cubas"} <= rio
    assert not rio & {"Os Maias", "Inocência", "Iracema"}
    assert "Uma Família Inglesa" in titles(shelf, "Portugal")
    assert titles(shelf, "crônica") == ["Prosas Bárbaras"]
    assert titles(shelf, "infantil") == ["Era uma vez..."]
    assert titles(shelf, "autobiografia") == [
        "Como e porque sou romancista", "Minha Formação"]


def test_ficcao_is_no_longer_one_story_in_english(shelf):
    found = set(titles(shelf, "ficção"))
    assert {"Dom Casmurro", "Papéis Avulsos", "Iracema",
            "Os Maias", "The Shelf at the End of the Street"} \
        <= found
    assert len(found) > 30
    # Invented prose only: no poetry, plays, chronicles, or the
    # autobiography dressed as fiction.
    assert not found & {
        "Cantos", "Prosas Bárbaras",
        "Como e porque sou romancista", "Minha Formação",
        "A Morgadinha de Val-D'Amores / Entre a Flauta e a Viola"}


def test_genre_tags_do_not_reopen_the_hidden_tag_flood(shelf):
    # "dom" is still Dom Casmurro alone, never domínio público.
    assert titles(shelf, "dom") == ["Dom Casmurro"]
    # Prefixes a reader types on purpose do work for genres.
    assert "Dom Casmurro" in titles(shelf, "roman")


# -- visible doors ------------------------------------------------

def test_genre_shortcuts_count_what_their_click_shows(shelf):
    _tags, authors, counts = _shelf_vocabulary(shelf, "pt-BR")
    assert counts["romance"] == 30
    assert counts["poesia"] == 3 and counts["teatro"] == 2
    for genre, count in counts.items():
        shown = search_records(
            list(shelf.records.values()), "", limit=1000,
            filters=SearchFilters(tags=(genre,)))
        assert count == len({r.work_id for r in shown}), genre
    assert "Machado de Assis" in authors
    assert "Eça de Queirós" in authors
    page = _search_form(language="pt-BR", node=shelf,
                        genre_shortcuts=True)
    assert "Explorar por gênero:" in page
    assert '/search?tag=romance">romance (30)</a>' in page
    assert 'id="liv-authors"' in page
    assert 'list="liv-authors"' in page
    # A shelf whose records claim no genre offers no door.
    bare = Node()
    bare.add_work(b"plain", Identity.generate(), title="Plain",
                  author="Nobody", language="pt", format="txt",
                  tags=["mine"])
    assert "Explorar por gênero:" not in _search_form(
        language="pt-BR", node=bare, genre_shortcuts=True)


def test_channel_book_arrives_tagged_and_unknown_stays_plain():
    node = Node()
    identity = Identity.generate()
    data = b"stand-in bytes for the channel"
    book = ChannelBook(
        title="Os Sertões", author="Euclides da Cunha", year=1902,
        language="pt", format="pdf", size=len(data),
        sha256=hashlib.sha256(data).hexdigest(), edition="",
        license="Public domain", provenance="test",
        file="books/os-sertoes.pdf")
    download_book(node, identity, book, fetcher=lambda url: data)
    record = next(iter(node.records.values()))
    assert {"história", "sertão", "Canudos"} <= set(record.tags)
    assert titles(node, "sertão") == ["Os Sertões"]
    other = ChannelBook(
        title="Contos", author="Someone Else", year=1900,
        language="pt", format="epub", size=len(data) + 1,
        sha256=hashlib.sha256(data + b"!").hexdigest(), edition="",
        license="Public domain", provenance="test",
        file="books/contos.epub")
    download_book(node, identity, other,
                  fetcher=lambda url: data + b"!")
    plain = [r for r in node.records.values()
             if r.title == "Contos"][0]
    assert plain.tags == ["classic", "public-domain",
                          "collection-channel"]


def test_stocking_click_repairs_old_starter_tags_only(
        monkeypatch):
    """A shelf stocked before genres existed: nothing re-signs
    behind the reader's back, and the stocking click repairs
    this shelf's own starter record -- never another curator's
    record, never a work the reader brought."""
    work = StarterWork(
        title="Um Clássico de Teste", language="pt",
        tags=("classic", "public-domain", "starter-commons",
              "romance", "ficção"),
        text="Era uma vez um romance de teste.\n",
        author="Autora Antiga", year=1890)
    monkeypatch.setattr(starter_module, "_starter_works",
                        lambda: (work,))
    node = Node()
    identity = Identity.generate()
    node.add_work(
        work.data, identity, title=work.title,
        author=work.record_author, language="pt", format="txt",
        year=1890, license=work.record_license,
        provenance=work.record_provenance,
        tags=["classic", "public-domain", "starter-commons"])
    stranger = Identity.generate()
    node.add_work(work.data, stranger, title=work.title,
                  author=work.record_author, language="pt",
                  format="txt", tags=["a stranger's words"])
    node.add_work(b"the reader's own book", identity,
                  title="Livro Meu", author="Eu", language="pt",
                  format="txt", tags=["meu-marcador"])
    assert starter_module.starter_stocking_needed(
        node, identity.public_key_hex)
    starter_module.seed_starter(node, identity,
                                respect_declined=True)
    own = [r for r in node.records_for(work.work_id)
           if r.curator == identity.public_key_hex]
    assert len(own) == 1 and own[0].tags == list(work.tags)
    theirs = [r for r in node.records_for(work.work_id)
              if r.curator == stranger.public_key_hex]
    assert len(theirs) == 1
    assert theirs[0].tags == ["a stranger's words"]
    mine = [r for r in node.records.values()
            if r.title == "Livro Meu"]
    assert mine[0].tags == ["meu-marcador"]
    # Current now: a second click signs nothing new.
    before = set(node.records)
    starter_module.seed_starter(node, identity,
                                respect_declined=True)
    assert set(node.records) == before


# -- P4: Portuguese rights on every record ------------------------

SIX = {"Cantos", "Amor de Salvação", "Prosas Bárbaras",
       "Como e porque sou romancista", "Marilia de Dirceo",
       "Inocência"}


def test_no_curated_or_starter_license_leaks_english():
    licenses = {source.title: source.license
                for source in CLASSIC_SOURCES}
    licenses.update({work.title: work.record_license
                     for work in _starter_works()})
    leaked = [title for title, text in licenses.items()
              if known_license("pt-BR", text) is None]
    assert leaked == []
    for title in SIX:
        plain = known_license("pt-BR", licenses[title])
        assert plain.startswith("Domínio público"), title
        assert "the author died" not in plain
        assert "Public domain" not in plain


def test_the_declared_limits_travel_into_portuguese():
    licenses = {source.title: source.license
                for source in CLASSIC_SOURCES}
    # Residual risk, unidentified epigraphs, directed sweeps:
    # translated whole, never dropped for a cleaner line.
    assert "Risco residual declarado" in known_license(
        "pt-BR", licenses["Inocência"])
    assert "não foram identificadas nome a nome" in known_license(
        "pt-BR", licenses["Cantos"])
    for title in ("Amor de Salvação",
                  "Como e porque sou romancista"):
        assert "não de leitura linha a linha" in known_license(
            "pt-BR", licenses[title])
    assert "mão disputada" in known_license(
        "pt-BR", licenses["Marilia de Dirceo"])
    # A curator's own words are still never translated for them.
    assert known_license(
        "pt-BR", "Public domain: the author died in 1900 and "
        "I say so myself.") is None
