"""0.4.15: removal must not destroy the only local copy, and
"most recent" must be chronological even inside one second."""

import http.client
import re
from urllib.parse import urlencode

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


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


def test_own_article_removed_then_brought_back_with_its_text(tmp_path):
    node = Node(name="trash", path=tmp_path)
    text = "Texto único que só existe aqui.\n".encode()
    record = node.add_work(
        text, Identity.generate(), title="Meu Artigo Único",
        author="Ana", format="md", language="pt", kind="opinion")
    client = Client(node)
    try:
        _, _, confirm = client.request(
            "GET", f"/remove/{record.work_id}")
        assert "lixeira" in confirm.lower()
        token = client.token(f"/remove/{record.work_id}")
        status, _, _ = client.request(
            "POST", f"/remove/{record.work_id}", {"token": token})
        assert status == 303
        assert not node.has_work(record.work_id)
        _, _, removed = client.request("GET", "/removed")
        assert "lixeira" in removed.lower()
        token = client.token("/removed")
        status, _, _ = client.request(
            "POST", f"/restore/{record.work_id}", {"token": token})
        assert status == 303
        assert node.has_work(record.work_id)
        assert node.get_work(record.work_id) == text
    finally:
        client.close()
    # And it survives a restart while waiting in the trash.
    node2 = Node(name="trash", path=tmp_path)
    assert node2.get_work(record.work_id) == text


def test_trash_survives_restart_before_restore(tmp_path):
    node = Node(name="trash2", path=tmp_path)
    record = node.add_work(
        b"guardado\n", Identity.generate(), title="Guardado",
        author="Ana", format="md", kind="legal")
    reader = Reader(node)
    reader.remove_work(record.work_id)
    again = Node(name="trash2", path=tmp_path)
    assert not again.has_work(record.work_id)
    assert Reader(again).restore_work(record.work_id)
    assert again.get_work(record.work_id) == b"guardado\n"


def test_recent_is_chronological_inside_one_second():
    node = Node(name="recent")
    identity = Identity.generate()
    # Titles chosen so alphabetical order is the reverse of the
    # order they were written in.
    for title in ("Alfa Primeiro", "Zulu Segundo", "Meio Terceiro"):
        node.add_work(title.encode(), identity, title=title,
                      author="Ana", format="md", kind="opinion")
    page = Reader(node).home(kind="opinion", sort="recent").decode()
    assert (page.find("Meio Terceiro") < page.find("Zulu Segundo")
            < page.find("Alfa Primeiro"))
    # The relevance explanation does not decorate the recent order.
    assert "Relevância conta" not in page


def test_relevance_ties_are_newest_first_and_text_says_so():
    node = Node(name="rel")
    identity = Identity.generate()
    for title in ("Alfa Velho", "Zulu Novo"):
        node.add_work(title.encode(), identity, title=title,
                      author="Ana", format="md", kind="opinion")
    page = Reader(node).home(
        kind="opinion", sort="relevance").decode()
    assert page.find("Zulu Novo") < page.find("Alfa Velho")
    assert "sem curtidas nem comentários" in page


def test_twin_editions_are_labelled_in_lists():
    node = Node(name="ed")
    identity = Identity.generate()
    old = node.add_work(b"v1\n", identity, title="Mesmo Título",
                        author="Ana", format="md", kind="legal")
    node.add_work(b"v2 melhor\n", identity, title="Mesmo Título",
                  author="Ana", format="md", kind="legal",
                  edition_of=old.work_id)
    page = Reader(node).home(kind="legal", sort="recent").decode()
    assert "edição mais nova" in page
    assert "há uma edição mais nova" in page
