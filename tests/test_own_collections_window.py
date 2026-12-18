"""Your own collections in the window, and a search that leads on.

Hidden clients found the collections page was a read-only showcase:
no way to create a list, no add/remove on a work's page, and a
"following one is your choice" sentence with no button behind it,
while the signed versioned backend (and its preservation pledges)
already existed behind the terminal. The same round found a quoted
phrase dying in the catalog search with no offer to look inside the
books already kept, a virgin shelf sent to the network instead of
the starter works it already ships, and the Portuguese tag on
screen (``clássico``) finding nothing because only the signed code
(``classic``) was indexed.

Following here is the node's pledge, proven by a sync that the
pinning policy would have refused -- never the policy's collection
filter, which would narrow the shelf to the lists it names.
"""

import http.client
import re
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, PinPolicy, SearchFilters
from cypherlibrary.catalog import Collection
from cypherlibrary.i18n import _OWN_TAGS_PT
from cypherlibrary.reader import (MAX_COLLECTION_CHOICES, Reader,
                                  serve_reader_in_thread)
from cypherlibrary.starter import STARTER_COLLECTION_NAME


def shelf_with_books():
    node = Node("shelf")
    curator = Identity.generate()
    one = node.add_work(
        "Capitu tinha olhos de ressaca.\n".encode(), curator,
        title="Dom Livro", author="Uma Autora", language="pt",
        format="txt", tags=["classic", "public-domain"])
    two = node.add_work(
        b"Outro texto inteiro.\n", curator, title="Segundo Livro",
        author="Outro Autor", language="pt", format="txt")
    return node, curator, one, two


def test_create_edit_and_history_are_the_signed_backend():
    node, _curator, one, two = shelf_with_books()
    reader = Reader(node)
    cid = reader.create_collection(
        {"name": "  Favoritos   da casa ",
         "description": "Para reler.\nSem pressa.",
         "submission_id": "a" * 32},
        [one.work_id, one.work_id])
    collection = node.collections[cid]
    assert collection.name == "Favoritos da casa"
    assert collection.work_ids == [one.work_id]
    assert collection.version == 1 and collection.verify()
    assert collection.curator == reader._own_curator_key()
    # The same form resent (a double click) signs no second series.
    assert reader.create_collection(
        {"name": "Favoritos da casa", "submission_id": "a" * 32},
        [one.work_id]) == cid
    assert len(node.collections) == 1

    saved = reader.edit_collection(
        cid, {"name": "Favoritos", "description": "",
              "submission_id": "b" * 32},
        [two.work_id, one.work_id])
    current = node.collections[saved]
    # Kept works keep their order; the new one joins at the end.
    assert current.work_ids == [one.work_id, two.work_id]
    assert current.version == 2 and current.previous == cid
    assert current.series == collection.series and current.verify()
    page = reader.collection_page(saved).decode()
    assert "Edit this collection" in page
    assert "There is no delete" in page
    assert "History" in page
    # Saving what is already signed signs no content-free version.
    assert reader.edit_collection(
        saved, {"name": "Favoritos", "description": ""},
        [one.work_id, two.work_id]) == saved
    assert len(node.collections) == 2
    # An old version is history, not an edit target.
    with pytest.raises(ValueError, match="older version"):
        reader.edit_collection(cid, {"name": "Voltar"}, [])


def test_empty_collection_and_work_page_add_remove():
    node, _curator, one, _two = shelf_with_books()
    reader = Reader(node)
    cid = reader.create_collection({"name": "Para depois"}, [])
    assert "empty for now" in reader.collection_page(cid).decode()
    page = reader.work_page(one.work_id).decode()
    assert "Your collections" in page
    assert "Add to this collection" in page
    added = reader.change_work_collection(one.work_id, cid, "add")
    assert node.collections[added].work_ids == [one.work_id]
    # Already so signs nothing new.
    assert reader.change_work_collection(
        one.work_id, added, "add") == added
    assert "Take it out" in reader.work_page(one.work_id).decode()
    emptied = reader.change_work_collection(
        one.work_id, added, "remove")
    assert node.collections[emptied].work_ids == []
    assert node.has_work(one.work_id)  # the book itself stays


def test_refusals_sign_nothing():
    node, _curator, one, _two = shelf_with_books()
    reader = Reader(node)
    unknown = "cl1-" + "0" * 64
    for fields, works in (
            ({"name": "   "}, []),
            ({"name": STARTER_COLLECTION_NAME}, []),
            ({"name": "x" * 501}, []),
            ({"name": "Ok", "description": "x" * 5001}, []),
            ({"name": "Ok"}, [unknown]),
            ({"name": "Ok"}, ["lixo"]),
            ({"name": "Ok"},
             [one.work_id] + [f"cl1-{i:064x}"
                              for i in range(MAX_COLLECTION_CHOICES)]),
    ):
        with pytest.raises(ValueError):
            reader.create_collection(fields, works)
    assert node.collections == {}


def test_someone_elses_and_starter_lists_are_not_edited_here():
    node, curator, one, _two = shelf_with_books()
    reader = Reader(node)
    theirs = node.publish_collection(
        curator, "Lista alheia", [one.work_id])
    with pytest.raises(ValueError, match="someone else"):
        reader.edit_collection(
            theirs.collection_id, {"name": "Minha"}, [])
    with pytest.raises(ValueError, match="someone else"):
        reader.change_work_collection(
            one.work_id, theirs.collection_id, "remove")
    # The starter list rides under this shelf's own key and the
    # starter button maintains it by name: renaming it here would
    # make that button refuse, editing it would be reverted.
    starter = node.publish_collection(
        reader._curator_identity(), STARTER_COLLECTION_NAME,
        [one.work_id])
    with pytest.raises(ValueError, match="starter collection"):
        reader.edit_collection(
            starter.collection_id, {"name": "Outra"}, [])
    page = reader.collection_page(starter.collection_id).decode()
    assert "not edited here" in page
    assert "Edit this collection" not in page
    # Nor is it offered on a work's page as a list to change.
    work = reader.work_page(one.work_id).decode()
    assert STARTER_COLLECTION_NAME not in work.split(
        "Your collections", 1)[1].split("<h2>", 1)[0]


def test_following_is_a_real_pledge_a_sync_keeps():
    origin, curator, one, two = shelf_with_books()
    listed = origin.publish_collection(
        curator, "Para guardar", [one.work_id, two.work_id])
    # This shelf's policy refuses Portuguese works, and it knows
    # only the signed list so far.
    node = Node("mine", pin_policy=PinPolicy(languages=["en"]))
    assert node.add_collection(listed)
    reader = Reader(node)
    page = reader.collection_page(listed.collection_id).decode()
    assert "Follow and keep this collection" in page
    assert "switches no network on" in page

    reader.follow_collection(listed.collection_id, "follow")
    assert listed.follow_id in node.pledges
    assert not node.has_work(one.work_id)  # nothing downloaded yet
    node.sync_from(origin)
    assert node.has_work(one.work_id) and node.has_work(two.work_id)
    # A followed work cannot be removed by accident, and the
    # removal page names the way out instead of ending there.
    assert node.is_pledged(one.work_id)
    removal = reader.remove_page(one.work_id).decode()
    assert "stop following that collection" in removal
    assert "you follow it" in reader.collections_page().decode()

    reader.follow_collection(listed.collection_id, "unfollow")
    assert listed.follow_id not in node.pledges
    assert node.has_work(one.work_id)  # stopping deletes nothing


def test_forked_list_offers_no_follow_and_no_edit():
    node, curator, one, two = shelf_with_books()
    base = node.publish_collection(curator, "Bifurcada",
                                   [one.work_id])
    leaders = []
    for name, work in (("Um lado", one), ("Outro lado", two)):
        rival = Collection(
            name=name, work_ids=[work.work_id], series=base.series,
            version=2, previous=base.collection_id)
        rival.sign_with(curator)
        assert node.add_collection(rival)
        leaders.append(rival)
    reader = Reader(node)
    with pytest.raises(ValueError, match="forked"):
        reader.follow_collection(leaders[0].collection_id, "follow")
    page = reader.collection_page(leaders[0].collection_id).decode()
    assert "Following is not offered" in page
    assert "Follow and keep" not in page


def test_large_list_edit_keeps_every_work_exactly():
    node, _curator, one, _two = shelf_with_books()
    reader = Reader(node)
    works = [one.work_id] + [f"cl1-{i:064x}"
                             for i in range(MAX_COLLECTION_CHOICES)]
    big = node.publish_collection(
        reader._curator_identity(), "Enorme", works)
    form = reader.collection_form_page(big.collection_id).decode()
    assert "works_unchanged" in form
    assert 'type="checkbox" name="work"' not in form
    saved = reader.edit_collection(
        big.collection_id, {"name": "Enorme, renomeada"}, [],
        works_unchanged=True)
    assert node.collections[saved].work_ids == works


def test_form_escapes_and_preselects_only_known_works():
    node = Node("shelf")
    curator = Identity.generate()
    hostile = node.add_work(
        b"texto", curator,
        title='<script>alert(1)</script>', author='"><b>X',
        language="pt", format="txt")
    reader = Reader(node)
    form = reader.collection_form_page(
        values={"name": '"><script>x</script>',
                "work_ids": [hostile.work_id]}).decode()
    assert "<script>alert" not in form
    assert "<script>x" not in form
    assert "&lt;script&gt;" in form
    assert " checked" in form


def test_zero_in_catalog_offers_inside_the_books():
    node, _curator, one, _two = shelf_with_books()
    reader = Reader(node)
    page = reader.search('"olhos de ressaca"').decode()
    assert "0 works match" in page
    assert "That phrase may be inside a book" in page
    href = re.search(r'href="(/search\?[^"]*full=1[^"]*)"', page)
    assert href, page
    params = urllib.parse.parse_qs(
        urllib.parse.urlparse(
            href.group(1).replace("&amp;", "&")).query)
    assert params["q"] == ['"olhos de ressaca"']
    # And the offered search really finds it.
    found = reader.search('"olhos de ressaca"',
                          full_text=True).decode()
    assert "Dom Livro" in found
    # Filters do not travel into the books, and the page says so.
    filtered = reader.search(
        "ressaca", filters=SearchFilters(languages=("en",))).decode()
    assert "do not travel into the books" in filtered
    # A search that found something offers no rescue it needs.
    assert "Search inside the books kept here" not in \
        reader.search("Dom Livro").decode()


def test_virgin_shelf_search_offers_the_starter_works():
    reader = Reader(Node("virgin"))
    page = reader.search("machado").decode()
    assert "keeps no books yet" in page
    assert 'action="/starter-works"' in page
    assert "Search inside the books kept here" not in page


def test_the_tag_on_screen_is_the_tag_you_can_search():
    node, _curator, one, _two = shelf_with_books()
    for typed in ("clássico", "classico", "CLÁSSICO", "classic",
                  "domínio público", "dominio publico",
                  "domínio-público", "public-domain", "public domain"):
        found = node.search("", filters=SearchFilters(tags=(typed,)))
        assert [r.work_id for r in found] == [one.work_id], typed
    for typed in ("clássico", "domínio público", "classic"):
        assert one.work_id in [r.work_id for r in node.search(typed)]
    # Every word LIV shows for its own tags, from the display map
    # itself, so display and search cannot drift apart again.
    for code, shown in _OWN_TAGS_PT.items():
        shelf = Node("tags")
        record = shelf.add_work(
            b"x", Identity.generate(), title="Obra", language="pt",
            format="txt", tags=[code])
        assert [r.work_id for r in shelf.search(
            "", filters=SearchFilters(tags=(shown,)))] == \
            [record.work_id], (code, shown)
        assert record.work_id in \
            [r.work_id for r in shelf.search(shown)], (code, shown)
    # A curator's own tag is still exactly as written.
    shelf = Node("own")
    shelf.add_work(b"x", Identity.generate(), title="Obra",
                   language="pt", format="txt", tags=["viagem"])
    assert shelf.search("", filters=SearchFilters(
        tags=("clássico",))) == []


def _request(base, method, path, fields=None):
    host, port = base.removeprefix("http://").split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=10)
    body = headers = None
    if fields is not None:
        body = urllib.parse.urlencode(fields, doseq=True)
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
    conn.request(method, path, body=body, headers=headers or {})
    response = conn.getresponse()
    text = response.read().decode()
    location = response.getheader("Location") or ""
    conn.close()
    return response.status, text, location


def test_collections_over_http_with_the_form_token():
    node, _curator, one, two = shelf_with_books()
    server, base = serve_reader_in_thread(node)
    try:
        status, form, _ = _request(base, "GET", "/collections/new")
        assert status == 200 and "Dom Livro" in form
        token = re.search(
            r'name="token" value="([^"]+)"', form).group(1)
        submission = re.search(
            r'name="submission_id" value="([^"]+)"', form).group(1)
        # Another website cannot read the token, so it cannot sign.
        status, _text, _ = _request(
            base, "POST", "/collections/new",
            {"token": "forged", "name": "Invadida"})
        assert status == 403 and node.collections == {}
        # A made-up work is refused with the form handed back.
        status, text, _ = _request(
            base, "POST", "/collections/new",
            {"token": token, "name": "Minha lista",
             "work": ["cl1-" + "0" * 64]})
        assert status == 400 and "Minha lista" in text
        assert node.collections == {}

        status, _text, location = _request(
            base, "POST", "/collections/new",
            {"token": token, "submission_id": submission,
             "name": "Minha lista", "description": "Boa.",
             "work": [one.work_id]})
        assert status == 303 and location.endswith("?created=1")
        status, page, _ = _request(base, "GET", location)
        assert status == 200
        assert "Minha lista" in page and "Dom Livro" in page
        cid = location.split("/collection/")[1].split("?")[0]

        # Add the second book from its own page, then take it out.
        status, work, _ = _request(
            base, "GET", f"/work/{two.work_id}")
        assert "Add to this collection" in work
        status, _text, location = _request(
            base, "POST", f"/collections/work/{two.work_id}",
            {"token": token, "collection": cid, "action": "add"})
        assert status == 303 and "collected=1" in location
        current = node.current_collections()[0]
        assert current.work_ids == [one.work_id, two.work_id]
        status, _text, location = _request(
            base, "POST", f"/collections/work/{two.work_id}",
            {"token": token,
             "collection": current.collection_id,
             "action": "remove"})
        assert status == 303 and "uncollected=1" in location
        assert node.current_collections()[0].work_ids == [one.work_id]

        status, _text, _ = _request(
            base, "GET", "/collections/edit/cl1col-" + "0" * 64)
        assert status == 404
        status, _text, _ = _request(base, "POST", "/collections/lixo",
                                     {"token": token})
        assert status == 404
    finally:
        server.shutdown()
        server.server_close()


def test_portuguese_collections_and_search(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    node, _curator, one, _two = shelf_with_books()
    reader = Reader(node)
    assert "Criar uma coleção sua" in reader.collections_page().decode()
    form = reader.collection_form_page().decode()
    for words in ("Criar sua coleção", "Nome da coleção",
                  "Obras nesta coleção", "não há botão de excluir",
                  "se você conectar"):
        assert words in form, words
    cid = reader.create_collection(
        {"name": "Favoritos"}, [one.work_id])
    page = reader.collection_page(cid).decode()
    assert "Editar esta coleção" in page
    assert "Não há excluir" in page
    assert "Suas coleções" in reader.work_page(one.work_id).decode()
    search = reader.search('"olhos de ressaca"').decode()
    assert "Buscar dentro dos livros guardados aqui" in search
    assert "Create your" not in form and "Your collections" not in page
