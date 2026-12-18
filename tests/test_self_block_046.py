"""A shelf must never block (or follow) itself.

Reproduced against the published 0.4.5 reader by a hidden
rigorous client: an article page offered Follow and Block beside
the reader's *own* comment, and the one-click Block POST — no
confirmation saying what would leave — purged everything the
shelf's own key had signed (two articles, two books, the comment
and a like: "4 records" became "0 records", records.json empty),
with no unblock anywhere in the interface and, the network off,
no copy for anything to come back from. Following yourself
worked too, and blocking someone else was the same blind click.

The CLI had refused an own-key block all along; the reader now
answers the same way in every path, blocking someone else goes
through a confirmation that counts exactly what leaves and what
stays, and the blocked list — the way back, the own key included
for shelves blocked before the guard — lives in the interface.
"""

import http.client
import re
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.cli import main as cli_main
from cypherlibrary.identity import pseudonym_for
from cypherlibrary.notes import SignedNote
from cypherlibrary.reader import Reader
from cypherlibrary.work import Manifest


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


def _own_shelf(tmp_path):
    """The reproduced shelf: own articles, books, comment, like."""
    node = Node(name="own-shelf", path=tmp_path / "shelf")
    reader = Reader(node)
    own = reader._curator_identity()
    articles = []
    for title, kind in (("Artigo um", "opinion"),
                        ("Artigo dois", "legal")):
        work_id, _ = reader.publish_text({
            "title": title, "author": "Autora de Prova", "language": "pt",
            "kind": kind, "license_choice": "CC BY 4.0",
            "license_custom": "", "tags": "", "edition_of": "",
            "text": f"Texto de {title}."})
        articles.append(work_id)
    books = [
        node.add_work(f"Conteúdo {title}\n".encode(), own,
                      title=title, format="txt").work_id
        for title in ("Livro próprio um", "Livro próprio dois")]
    node.publish_note(own, articles[0], "Meu comentário.")
    # A self-like signed before that was refused: planted as the
    # signed note gossip could still bring, because publish_like
    # no longer signs one. The block guard must protect it all
    # the same, and no count may call it a reader's like.
    old_like = SignedNote(work_id=articles[0], text="", kind="like")
    old_like.sign_with(own)
    assert node.add_note(old_like)
    return node, reader, own, articles, books


class _Client:
    def __init__(self, node):
        self.server, url = serve_reader_in_thread(node)
        self.conn = http.client.HTTPConnection(
            urllib.parse.urlparse(url).netloc, timeout=10)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()

    def get(self, path):
        self.conn.request("GET", path)
        response = self.conn.getresponse()
        return response.status, response.read().decode()

    def post(self, path, fields):
        self.conn.request(
            "POST", path, urllib.parse.urlencode(fields),
            {"Content-Type": "application/x-www-form-urlencoded"})
        response = self.conn.getresponse()
        return (response.status, response.getheader("Location"),
                response.read().decode())

    def token(self, path="/write"):
        return re.search(r'name="token" value="([^"]+)"',
                         self.get(path)[1]).group(1)


def test_own_content_offers_no_follow_or_block_anywhere(tmp_path):
    node, reader, own, articles, _books = _own_shelf(tmp_path)
    critic = Identity.generate()
    node.publish_note(critic, articles[0], "Comentário de outro.")
    key, other = own.public_key_hex, critic.public_key_hex

    # The article page: own byline and own comment carry neither
    # button; the other commenter keeps both, Block as a link to
    # the confirmation, never a one-click form.
    page = reader.work_page(articles[0]).decode()
    assert "Meu comentário." in page
    assert f"/block/{key}" not in page
    assert f"/follow/{key}" not in page
    assert f'href="/block/{other}?work={articles[0]}"' in page
    assert f'action="/block/{other}"' not in page
    assert f"/follow/{other}" in page

    # The own curator page says why, and offers neither.
    page = reader.curator_page(key).decode()
    assert "não há Seguir nem Bloquear" in page
    assert f"/follow/{key}" not in page
    assert f"/block/{key}" not in page
    # Someone else's curator page still offers Follow.
    node.add_work(b"Livro do outro\n", critic,
                  title="Livro do outro", format="txt")
    assert f"/follow/{other}" in reader.curator_page(other).decode()

    # The author inbox: the other commenter can be blocked (via
    # the confirmation), the own key never appears as a target.
    inbox = reader.my_articles_page().decode()
    assert f'href="/block/{other}?work={articles[0]}"' in inbox
    assert f"/block/{key}" not in inbox


def test_self_block_post_refused_and_catalog_intact(tmp_path):
    node, _reader, own, articles, _books = _own_shelf(tmp_path)
    key = own.public_key_hex
    before = (len(node.records), len(node.notes),
              sorted(r.title for r in node.records.values()))
    assert before[0] == 4  # the reproduced "4 records"
    with _Client(node) as client:
        token = client.token()
        # Even the confirmed final POST, hand-made, is refused.
        status, _where, page = client.post(f"/block/{key}", {
            "token": token, "confirmed": "1",
            "return_to": f"/work/{articles[0]}"})
        assert status == 400
        assert "chave de curador da sua própria prateleira" in page
        assert "nada foi mudado" in page
        assert 'name="confirmed"' not in page  # no form to submit
        # And so is the old one-click shape, without confirmation.
        status, _where, page = client.post(f"/block/{key}", {
            "token": token, "return_to": f"/work/{articles[0]}"})
        assert status == 400
        # The confirmation screen itself explains, never offers.
        status, page = client.get(
            f"/block/{key}?work={articles[0]}")
        assert status == 200
        assert "nada foi mudado" in page
        assert 'name="confirmed"' not in page
    assert (len(node.records), len(node.notes),
            sorted(r.title for r in node.records.values())) == before
    assert not node.trust_list.is_blocked(key)
    # Still signed here, never counted as a reader's like.
    assert node.signed_like(articles[0], key)
    assert node.likers_for(articles[0]) == set()
    # The node guard itself, for every caller that knows the key.
    with pytest.raises(ValueError, match="own curator key"):
        node.block_curator(key, own_key=key)
    assert len(node.records) == 4


def test_self_follow_refused_but_legacy_self_follow_undoable(tmp_path):
    node, reader, own, articles, _books = _own_shelf(tmp_path)
    key = own.public_key_hex
    with _Client(node) as client:
        status, _where, page = client.post(f"/follow/{key}", {
            "token": client.token(), "action": "follow",
            "return_to": "/following"})
        assert status == 400
        assert "você não pode seguir a si mesmo" in page
        assert not node.is_following(key)
        # A self-follow stored before the guard is not stuck: the
        # one button the own key may show is Unfollow, and it works.
        node.followed_curators.add(key)
        assert f"/follow/{key}" in reader.following_page().decode()
        status, _where, _page = client.post(f"/follow/{key}", {
            "token": client.token(), "action": "unfollow",
            "return_to": "/following"})
        assert status == 303
        assert not node.is_following(key)
    with pytest.raises(ValueError, match="own curator key"):
        node.follow_curator(key, own_key=key)


def _third_party_material(node, own, articles, books):
    """One other key with material of every kind the purge counts:
    a book only it catalogued (complete copy here), a catalog-only
    work with an unfinished download, a record for a shared book
    (which stays), a collection, a comment and a like."""
    other = Identity.generate()
    solo = node.add_work(b"So dele\n", other, title="Só dele",
                         format="txt")
    origin = Node(name="origin")
    far = origin.add_work(b"Longe\n", other, title="Longe",
                          format="txt")
    assert node.add_record(far)
    node.pending[far.work_id] = Manifest(
        work_id=far.work_id, size=6, chunk_size=6,
        chunk_ids=["0" * 64])
    shared_bytes = node.get_work(books[0])
    node.add_work(shared_bytes, other, title="Mesmo livro, outra mão",
                  format="txt")
    node.publish_collection(other, "Lista dele", [solo.work_id])
    node.publish_note(other, articles[0], "Comentário dele.")
    node.publish_like(other, articles[0])
    return other, solo, far


def test_confirmation_counts_exactly_what_leaves_and_stays(tmp_path):
    node, reader, own, articles, books = _own_shelf(tmp_path)
    other, solo, far = _third_party_material(
        node, own, articles, books)
    node.follow_curator(other.public_key_hex)
    preview = node.block_curator_preview(other.public_key_hex)
    assert preview == {
        "curator": other.public_key_hex, "records": 3, "works": 3,
        # The shared book stays under the own record.
        "works_leaving": 2, "collections": 1, "notes": 2,
        "copies_kept": 1, "pending_dropped": 1,
        "following": True, "blocked": False}
    page = reader.block_page(
        other.public_key_hex, articles[0]).decode()
    assert pseudonym_for(other.public_key_hex) in page
    assert "3 registros assinados por esta chave" in page
    assert "1 coleção" in page and "2 notas assinadas" in page
    assert "2 obras saem do catálogo desta prateleira" in page
    assert "1 cópia completa já neste computador fica no disco" in page
    assert "1 download inacabado" in page
    assert "Você segue este curador" in page
    assert "nenhuma outra prateleira é tocada" in page
    assert "não traz de volta sozinho" in page
    assert "Com a rede desligada, nada volta" in page
    assert 'name="confirmed" value="1"' in page
    # Looking at the screen changed nothing.
    assert not node.trust_list.is_blocked(other.public_key_hex)
    assert node.records_for(solo.work_id)
    assert far.work_id in node.pending


def test_blocking_another_needs_confirmation_then_works(tmp_path):
    node, _reader, own, articles, books = _own_shelf(tmp_path)
    other, solo, far = _third_party_material(
        node, own, articles, books)
    key = other.public_key_hex
    with _Client(node) as client:
        token = client.token()
        # A forged token blocks nothing, confirmed or not.
        status, _w, _p = client.post(f"/block/{key}", {
            "token": "forged", "confirmed": "1"})
        assert status == 403
        # The old blind one-click POST blocks nothing either: it
        # is answered with the confirmation screen.
        status, _w, page = client.post(f"/block/{key}", {
            "token": token, "return_to": f"/work/{articles[0]}"})
        assert status == 400
        assert "Bloquear este curador?" in page
        assert not node.trust_list.is_blocked(key)
        assert node.records_for(solo.work_id)
        # The confirmation's own form, submitted as rendered.
        status, page = client.get(f"/block/{key}?work={articles[0]}")
        form = re.search(
            rf'<form action="/block/{key}"[^>]*>(.*?)</form>',
            page, re.S).group(1)
        fields = dict(re.findall(
            r'name="([^"]+)" value="([^"]*)"', form))
        status, where, _p = client.post(f"/block/{key}", fields)
        assert status == 303
        assert where == f"/work/{articles[0]}"  # still here to read
    assert node.trust_list.is_blocked(key)
    assert node.records_for(solo.work_id) == []
    assert node.records_for(far.work_id) == []
    assert far.work_id not in node.pending
    # The shared book stayed, under the own record only; the
    # complete copy of the solo book kept its bytes, off listings.
    assert [r.curator for r in node.records_for(books[0])] == [
        own.public_key_hex]
    assert node.has_work(solo.work_id)
    assert node.notes_for(articles[0]) and all(
        n.curator == own.public_key_hex
        for n in node.notes_for(articles[0]))
    assert not node.collection_items_for_curator(key)


def test_blocked_list_unblocks_and_says_what_does_not_return(tmp_path):
    node, reader, own, articles, books = _own_shelf(tmp_path)
    other, solo, _far = _third_party_material(
        node, own, articles, books)
    key = other.public_key_hex
    # The way back is visible before anyone is blocked or followed.
    assert 'href="/blocked"' in reader.following_page().decode()
    assert "Você não bloqueou nenhum curador" in \
        reader.blocked_page().decode()
    node.block_curator(key)
    with _Client(node) as client:
        status, page = client.get("/blocked")
        assert status == 200
        assert pseudonym_for(key) in page and key in page
        assert "não volta sozinho" in page
        assert "Com a rede desligada, nada volta" in page
        form = re.search(
            rf'<form action="/unblock/{key}"[^>]*>(.*?)</form>',
            page, re.S).group(1)
        fields = dict(re.findall(
            r'name="([^"]+)" value="([^"]*)"', form))
        # Token-guarded: a forged token unblocks nobody.
        status, _w, _p = client.post(
            f"/unblock/{key}", {**fields, "token": "forged"})
        assert status == 403
        assert node.trust_list.is_blocked(key)
        status, where, _p = client.post(f"/unblock/{key}", fields)
        assert (status, where) == (303, "/blocked")
    assert not node.trust_list.is_blocked(key)
    # Honest limit, kept: unblocking restored nothing by itself.
    assert node.records_for(solo.work_id) == []
    # But the shelf accepts the key again from a future source.
    origin = Node(name="again")
    record = origin.add_work(b"So dele\n", other, title="Só dele",
                             format="txt")
    assert node.add_record(record)


def test_own_key_blocked_before_the_guard_recovers_in_the_ui(tmp_path):
    """The 0.4.5 victim: own key already blocked, catalog purged.
    The blocked list names it as the shelf's own and unblocks it,
    no terminal involved."""
    node, reader, own, _articles, _books = _own_shelf(tmp_path)
    key = own.public_key_hex
    node.block_curator(key)  # a bare Node knows no own key: the old bug
    assert node.records == {}
    page = reader.blocked_page().decode()
    assert "a chave da sua própria prateleira" in page
    assert f'action="/unblock/{key}"' in page
    with _Client(node) as client:
        status, _w, _p = client.post(f"/unblock/{key}", {
            "token": client.token(), "page": "1"})
        assert status == 303
    assert not node.trust_list.is_blocked(key)
    # The shelf signs and keeps its own material again.
    work_id, _ = reader.publish_text({
        "title": "De volta", "author": "Autora de Prova", "language": "pt",
        "kind": "opinion", "license_choice": "CC BY 4.0",
        "license_custom": "", "tags": "", "edition_of": "",
        "text": "Texto novo."})
    assert node.records_for(work_id)


def test_blocked_list_pages_and_english(tmp_path, monkeypatch):
    node = Node(name="many", path=tmp_path / "shelf")
    for i in range(101):
        node.trust_list.block(f"{i:064x}")
    reader = Reader(node)
    first = reader.blocked_page().decode()
    assert "Mostrando 1–100 de 101 curadores bloqueados" in first
    assert first.count("/unblock/") == 100
    assert reader.blocked_page(2).decode().count("/unblock/") == 1
    # A page past the end clamps; a malformed one is reported.
    assert reader.blocked_page(999).decode().count("/unblock/") == 1
    assert "Nada foi listado" in reader.blocked_page(
        error="page deve ser um número inteiro").decode()
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "en")
    english = Reader(Node(name="en"))
    other = Identity.generate()
    page = english.block_page(other.public_key_hex).decode()
    assert "Block this curator?" in page
    assert "0 catalog records" in page
    assert "With the network off, nothing returns" in page
    assert "Curators you blocked" in english.blocked_page().decode()


def test_cli_follow_add_refuses_the_own_key(tmp_path, capsys):
    node, _reader, own, _articles, _books = _own_shelf(tmp_path)
    data = str(tmp_path / "shelf")
    assert cli_main(["--data", data, "follow", "add",
                     own.public_key_hex]) == 1
    assert "own curator key" in capsys.readouterr().err
    assert cli_main(["--data", data, "trust", "block",
                     own.public_key_hex]) == 1
    assert len(Node(name="reopen", path=tmp_path / "shelf").records) == 4
