"""Removing a book from your shelf, inside the app (0.3.0).

Until now the only way to stop keeping a work was the terminal
(``unpin``): a person who installed the LIV as software could add
books, read them, and never take one off the shelf. Now the work
page offers removal with a confirmation step that says plainly what
it does and does not do — the local copy goes, the catalog record
stays, sync does not quietly bring it back, nobody else's shelf is
touched, reading progress is kept — the book leaves the shelf
listings, and "books you removed" is the way back. A bundled
starter classic restores from the copy that ships with the software,
with no new signature; any other book is allowed again and returns
only from a source. A pledged work refuses in plain words. Every
state change is a token-guarded POST.
"""

import http.client
import re
from urllib.parse import urlencode

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    # The suite pins English (conftest); these assert the pt-BR a
    # Brazilian reader actually meets.
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def shelf_with_book(title="Livro Para Remover"):
    node = Node(name="remove-030")
    identity = Identity.generate()
    record = node.add_work(
        "Era uma vez um livro removível.\n".encode(),
        identity, title=title, author="Ana Autora",
        format="txt", language="pt", license="Public domain")
    return node, identity, record


class Client:
    def __init__(self, node):
        self.server, base = serve_reader_in_thread(node)
        self.host = base.split("://", 1)[1]

    def request(self, method, path, fields=None):
        conn = http.client.HTTPConnection(self.host, timeout=10)
        body = urlencode(fields) if fields is not None else None
        headers = ({"Content-Type":
                    "application/x-www-form-urlencoded"}
                   if body is not None else {})
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        data = response.read().decode("utf-8", "replace")
        conn.close()
        return response.status, dict(response.getheaders()), data

    def token(self, path):
        _, _, page = self.request("GET", path)
        return re.search(r'name="token" value="([^"]+)"', page).group(1)

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def test_work_page_offers_removal_and_confirmation_is_honest():
    node, _, record = shelf_with_book()
    reader = Reader(node)
    page = reader.work_page(record.work_id).decode()
    assert f"/remove/{record.work_id}" in page
    assert "Remover da minha prateleira" in page
    confirm = reader.remove_page(record.work_id).decode()
    # What it does, and what it does not do, in plain Portuguese.
    assert "cópia guardada neste computador" in confirm
    assert "catálogo" in confirm
    assert "não volta sozinho" in confirm  # plain words since 0.4.9
    assert "prateleira de ninguém" in confirm
    assert "progresso" in confirm
    assert "Livro Para Remover" in confirm
    assert 'method="post"' in confirm
    assert "Cancelar" in confirm
    # Nothing removed by merely looking.
    assert node.has_work(record.work_id)


def test_remove_post_needs_token_then_book_leaves_the_shelf():
    node, _, record = shelf_with_book()
    keep = node.add_work(b"outro livro\n", Identity.generate(),
                         title="Livro Que Fica", format="txt",
                         language="pt", license="Public domain")
    client = Client(node)
    try:
        status, _, _ = client.request(
            "POST", f"/remove/{record.work_id}", {"token": "errado"})
        assert status == 403
        assert node.has_work(record.work_id)
        token = client.token(f"/remove/{record.work_id}")
        status, headers, _ = client.request(
            "POST", f"/remove/{record.work_id}", {"token": token})
        assert status == 303
        assert headers["Location"] == "/removed"
        assert not node.has_work(record.work_id)
        assert record.work_id in node.declined
        assert node.records_for(record.work_id)  # catalog record stays
        assert node.has_work(keep.work_id)
        _, _, shelf = client.request("GET", "/shelf")
        assert "Livro Para Remover" not in shelf
        assert "Livro Que Fica" in shelf
        assert "/removed" in shelf  # the way back is visible
        _, _, removed = client.request("GET", "/removed")
        assert "Livro Para Remover" in removed
        assert "Trazer de volta" in removed
        _, _, work = client.request("GET", f"/work/{record.work_id}")
        assert "você removeu" in work.lower()
    finally:
        client.close()


def test_restore_allows_again_without_promising_bytes():
    node, _, record = shelf_with_book()
    node.unpin(record.work_id)
    client = Client(node)
    try:
        status, _, _ = client.request(
            "POST", f"/restore/{record.work_id}", {"token": "x"})
        assert status == 403
        token = client.token("/removed")
        status, headers, _ = client.request(
            "POST", f"/restore/{record.work_id}", {"token": token})
        assert status == 303
        assert record.work_id not in node.declined
        # Honest: allowing again fetches nothing by itself.
        assert not node.has_work(record.work_id)
        _, _, shelf = client.request("GET", "/shelf")
        assert "Livro Para Remover" in shelf
    finally:
        client.close()


def test_bundled_starter_classic_restores_its_bytes_unsigned():
    from cypherlibrary.starter import seed_starter
    node = Node(name="remove-starter")
    identity = Identity.generate()
    seed_starter(node, identity)
    classic = next(r for r in node.records.values()
                   if "classic" in r.tags)
    before = len(node.records)
    node.unpin(classic.work_id)
    assert not node.has_work(classic.work_id)
    reader = Reader(node)
    assert reader.restore_work(classic.work_id) is True
    assert node.has_work(classic.work_id)
    assert classic.work_id not in node.declined
    assert len(node.records) == before  # no duplicate signature


def test_pledged_work_refuses_in_plain_portuguese():
    node, identity, record = shelf_with_book()
    collection = node.publish_collection(
        identity, "Guardar sempre", [record.work_id])
    node.pledge_collection(collection.follow_id)
    reader = Reader(node)
    confirm = reader.remove_page(record.work_id).decode()
    assert "compromisso" in confirm
    client = Client(node)
    try:
        # Even a hand-made POST with a real token is refused cleanly.
        token = client.token(f"/work/{record.work_id}")
        status, _, body = client.request(
            "POST", f"/remove/{record.work_id}", {"token": token})
        assert status == 400
        assert "compromisso" in body
        assert "pledge list" not in body  # no terminal in the path
        assert node.has_work(record.work_id)
    finally:
        client.close()


def test_unknown_and_catalog_only_works():
    node, _, record = shelf_with_book()
    reader = Reader(node)
    assert reader.remove_page("cl1-" + "0" * 64) is None
    # Catalog-only: removal still means "do not bring this here".
    other = Node(name="remove-other")
    far = other.add_work(b"longe\n", Identity.generate(),
                         title="Livro Distante", format="txt",
                         language="pt", license="Public domain")
    node.add_record(far)
    confirm = reader.remove_page(far.work_id).decode()
    assert "Livro Distante" in confirm
    node.unpin(far.work_id)
    assert "Livro Distante" not in reader.home().decode()
    assert "Livro Distante" in reader.removed_page().decode()


def test_reading_progress_kept_and_continue_reading_drops_it():
    node, _, record = shelf_with_book()
    reader = Reader(node)
    reader.reading.set(record.work_id, "reading", 40, "capítulo 3")
    node.unpin(record.work_id)
    assert reader.reading.get(record.work_id).percent == 40
    assert "Livro Para Remover" not in reader.home().decode()


def test_showcase_read_does_not_resurrect_removed_classics():
    from cypherlibrary.showcase import SHOWCASE_TITLE
    from cypherlibrary.starter import seed_starter
    node = Node(name="remove-showcase")
    seed_starter(node, Identity.generate())
    showcase = next(r for r in node.records.values()
                    if r.title == SHOWCASE_TITLE)
    other = next(r for r in node.records.values()
                 if "classic" in r.tags
                 and r.work_id != showcase.work_id)
    node.unpin(showcase.work_id)
    node.unpin(other.work_id)
    reader = Reader(node)
    assert reader.showcase_read_work_id() == showcase.work_id
    assert node.has_work(showcase.work_id)  # the click asked for it
    assert not node.has_work(other.work_id)  # the rest stays removed
    assert other.work_id in node.declined
