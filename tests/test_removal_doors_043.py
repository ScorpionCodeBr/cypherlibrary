"""A removed book stays removed (0.4.3).

The technical hidden client proved doors that would quietly
resurrect a book removed in 0.3.0: the signed channel listed it
as "new" again (and with automatic download on, fetched it back
with no click), seeding the starter works from the app re-pinned
every removed classic, and a sync round already under way could
pin a work removed after its wanted list was computed -- or while
its chunks were in flight. It also found that ``unpin`` accepted
any string: one typo in the terminal wrote a non-ID into
``declined.json``, and the fail-closed load then refused to start
the shelf at all.

Semantics decided for the starter button: removing is the
reader's decision, so the button stocks what is missing, never
resurrects what was removed, and says on screen how many removals
it respected, pointing at Books and articles you removed as the individual way
back. Only the reader's own click (Bring it back, an explicit
download, Read on the showcase) undoes a removal.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.channel import ChannelBook, new_books
from cypherlibrary.reader import Reader
from cypherlibrary.showcase import SHOWCASE_TITLE
from cypherlibrary.starter import seed_starter, starter_work_id_for_title


def channel_book(title, author, sha256="a" * 64):
    return ChannelBook(
        title=title, author=author, year=1900, language="pt",
        format="epub", size=1000, sha256=sha256, edition="",
        license="Public domain", provenance="", file="books/x.epub")


def test_channel_never_offers_a_removed_book_again():
    node = Node(name="doors-channel")
    record = node.add_work(
        b"livro removido\n", Identity.generate(),
        title="Dom Removido", author="Ana Autora", format="txt",
        language="pt", license="Public domain")
    node.unpin(record.work_id)
    same_bytes = channel_book("Outro Titulo", "Outra Pessoa",
                              sha256=record.work_id.removeprefix("cl1-"))
    other_edition = channel_book("Dom Removido", "Ana Autora",
                                 sha256="b" * 64)
    fresh = channel_book("Livro Novo", "Ana Autora", sha256="c" * 64)
    assert new_books(node, [same_bytes, other_edition, fresh]) == [fresh]


def test_app_starter_button_respects_removed_classics():
    node = Node(name="doors-seed")
    identity = Identity.generate()
    seed_starter(node, identity)
    classic = next(r for r in node.records.values()
                   if "classic" in r.tags)
    node.unpin(classic.work_id)
    reader = Reader(node)
    reader._identity = identity
    report = reader.seed_starter_works()
    assert not node.has_work(classic.work_id)
    assert classic.work_id in node.declined
    assert report["skipped_removed"] == 1


def test_starter_notice_says_how_many_removals_were_respected():
    reader = Reader(Node(name="doors-notice"))
    reader.display.language = "pt-BR"
    one = reader.home(starter_notice=True,
                      starter_skipped_removed=1).decode("utf-8")
    assert ("1 livro que você tinha removido continua removido"
            in one)
    assert 'href="/removed"' in one
    assert "Livros e artigos que você removeu" in one
    two = reader.home(starter_notice=True,
                      starter_skipped_removed=2).decode("utf-8")
    assert ("2 livros que você tinha removido continuam removidos"
            in two)
    none = reader.home(starter_notice=True).decode("utf-8")
    assert "que você tinha removido" not in none


def test_showcase_read_still_works_when_removal_outlived_record():
    # Respecting removals must not break the showcase: a removal
    # whose catalog record is gone has nothing to restore under,
    # and clicking Read is consent for that one book.
    node = Node(name="doors-showcase")
    showcase_id = starter_work_id_for_title(SHOWCASE_TITLE)
    node.declined.add(showcase_id)
    reader = Reader(node)
    reader._identity = Identity.generate()
    assert reader.showcase_read_work_id() == showcase_id
    assert node.has_work(showcase_id)


def test_unpin_refuses_a_bad_id_before_writing_anything(tmp_path):
    node = Node(name="doors-id", path=tmp_path)
    with pytest.raises(ValueError):
        node.unpin("lixo")
    with pytest.raises(ValueError):
        node.unpin("cl1-XYZ")
    assert not node.declined
    # The shelf still starts: nothing poisonous was persisted.
    assert Node(name="doors-id", path=tmp_path) is not None


def _origin_and_shelf():
    origin = Node(name="doors-origin")
    record = origin.add_work(
        b"bytes que nao devem voltar\n", Identity.generate(),
        title="Nao Volte", author="Ana", format="txt",
        language="pt", license="Public domain")
    shelf = Node(name="doors-shelf")
    shelf.add_record(record)
    return origin, shelf, record


def test_sync_round_rechecks_removal_before_pinning():
    # Wanted is computed from the catalog; a removal landing after
    # that (here: during record ingest, via a fetch filter with a
    # side effect standing in for the reader's click) must still
    # win over the round.
    origin, shelf, record = _origin_and_shelf()

    def remove_then_accept(rec):
        shelf.declined.add(rec.work_id)
        return True

    shelf.sync_from(origin, fetch_accept=remove_then_accept)
    assert not shelf.has_work(record.work_id)
    assert record.work_id not in shelf.pinned


def test_removal_while_chunks_in_flight_wins_over_the_download():
    origin, shelf, record = _origin_and_shelf()

    class RemovingChunks(dict):
        def get(self, cid, default=None):
            shelf.declined.add(record.work_id)
            return super().get(cid, default)

    origin.chunks = RemovingChunks(origin.chunks)
    shelf.sync_from(origin)
    assert not shelf.has_work(record.work_id)
    assert record.work_id not in shelf.pinned
    assert record.work_id not in shelf.pending
