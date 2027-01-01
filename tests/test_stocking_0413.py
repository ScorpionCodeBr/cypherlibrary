"""Stocking a shelf says what it is doing (0.4.13).

Reproduced against the published 0.4.12, fresh shelf over HTTP:
``POST /showcase/read`` and ``POST /starter-works`` answered no
byte at all until every bundled classic was decoded, signed and
saved -- the first click a new reader ever makes, met with a
silent screen -- and then answered a bare redirect. The 0.4.5
preparation page fixed that silence for opening a book, but
stocking signs with the shelf's key, so its token-guarded POST
cannot simply become an open GET another website could trigger.

Now a valid click that really has shelving ahead is answered at
once with a plain waiting page (meta refresh, no script), and the
consent that POST proved is kept on this machine as one step under
a strong random name: claimed exactly once, expiring, few kept. An
invented, expired or used name stocks nothing. Everything already
here goes straight on, with no wait invented; removals stay
removed; the showcase book removed comes back alone.

Two smaller dishonesties from the same screens close here too.
Books sat in labelled groups, alphabetical by author then title,
with nothing saying so -- and the pager claimed "by title" for
every order there was, relevance and recent included, while its
page links dropped the order they were paging. And the page every
removal waits in called itself books-only while holding articles.
"""

import http.client
import re
import shutil
import time
import urllib.parse

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.reader import MAX_STOCKING_STEPS, Reader
from cypherlibrary.showcase import SHOWCASE_TITLE

CURATOR = "c" * 64


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _request(base, method, path, fields=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=120)
    body = (urllib.parse.urlencode(fields)
            if fields is not None else None)
    conn.request(method, path, body=body, headers=(
        {"Content-Type": "application/x-www-form-urlencoded"}
        if body is not None else {}))
    response = conn.getresponse()
    text = response.read().decode("utf-8", "replace")
    headers = dict(response.getheaders())
    conn.close()
    return response.status, headers, text


def _token(page):
    return re.search(r'name="token" value="([^"]+)"', page).group(1)


def _step(waiting):
    return re.search(
        r'<meta http-equiv="refresh" content="1; url=([^"]+)">',
        waiting).group(1)


def _land(base, step):
    """Follow the state page the way its own refresh does.

    Since the stocking-progress cycle (2026-12-18) claiming the
    step starts the work in the background and answers its real
    count until the landing; the endings asserted below are the
    same ones the old blocking GET produced.
    """
    deadline = time.monotonic() + 180
    while True:
        answer = _request(base, "GET", step)
        if answer[0] != 200 or time.monotonic() > deadline:
            return answer
        time.sleep(0.1)


@pytest.fixture(scope="module")
def _stocked_template(tmp_path_factory):
    """One really stocked shelf on disk, copied per test: seeding
    the classics is the slow work this cycle is about, and a test
    about a removal should not pay it again."""
    path = tmp_path_factory.mktemp("stocked-0413") / "shelf"
    Reader(Node(path=path, name="stocking-0413")).seed_starter_works()
    return path


def _stocked(tmp_path, template):
    path = tmp_path / "shelf"
    shutil.copytree(template, path)
    return Node(path=path, name="stocking-0413")


def _classic(node, skip=()):
    return next(r for r in node.records.values()
                if "classic" in r.tags and r.work_id not in skip
                and r.title != SHOWCASE_TITLE)


def test_fresh_starter_click_is_answered_at_once_then_stocks(
        tmp_path):
    node = Node(path=tmp_path / "shelf", name="stocking-fresh")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        token = _token(home)
        status, headers, waiting = _request(
            base, "POST", "/starter-works", {"token": token})
        # The page first, the work after: nothing shelved yet, in
        # plain Portuguese, no script, no percentage or exact time
        # promised, and a way onward if the refresh does not happen.
        assert status == 200
        assert "está colocando as obras iniciais na sua " \
               "prateleira" in waiting
        assert "você não precisa fazer nada" in waiting
        assert "Nada é baixado" in waiting
        assert "Tudo o que você removeu continua removido" in waiting
        assert "<script" not in waiting
        assert "default-src 'none'" in \
            headers["Content-Security-Policy"]
        strip = waiting.split('class="reading-strip">')[1] \
            .split("</p>")[0]
        assert "%" not in strip
        # The work may already be under way -- since 0.42.33 the
        # click starts it in the same breath (hidden clients on
        # 0.42.31, hurried F1); what this page still promises is
        # only that the answer itself did not wait for it.
        step = _step(waiting)
        assert re.fullmatch(r"/stocking/[A-Za-z0-9_-]{32,64}", step)
        assert f'href="{step}">' in waiting
        assert "Continuar agora" in waiting

        status, headers, _ = _land(base, step)
        assert status == 303
        assert headers["Location"] == "/shelf?starter=1"
        assert node.records and node.manifests

        # Everything here now: the same click goes straight
        # through, with no wait invented for work that is not there.
        _, _, help_page = _request(base, "GET", "/help")
        status, headers, body = _request(
            base, "POST", "/starter-works",
            {"token": _token(help_page)})
        assert status == 303
        assert headers["Location"] == "/shelf?starter=1"
        assert "colocando" not in body

        # The claimed name is spent: even with the shelf emptied
        # behind it, replaying it stocks nothing and says no more
        # than that it no longer counts.
        node.records.clear()
        node.manifests.clear()
        status, _, gone = _request(base, "GET", step)
        assert status == 400
        assert "Este passo não vale mais" in gone
        assert "nada foi feito agora" in gone
        assert not node.records and not node.manifests
    finally:
        server.shutdown()
        server.server_close()


def test_fresh_showcase_click_waits_honestly_then_the_book(tmp_path):
    node = Node(path=tmp_path / "shelf", name="stocking-showcase")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        status, _, waiting = _request(
            base, "POST", "/showcase/read", {"token": _token(home)})
        assert status == 200
        assert "está colocando este livro na sua prateleira" in waiting
        # 0.42.30: the click shelves this book alone, and the
        # page no longer promises the whole starter shelf.
        assert "as obras iniciais vêm junto" not in waiting
        assert "Toda outra obra que você removeu continua " \
               "removida" in waiting
        assert not node.records

        status, headers, _ = _land(base, _step(waiting))
        assert status == 303
        showcase = next(r for r in node.records.values()
                        if r.title == SHOWCASE_TITLE)
        assert headers["Location"] == f"/read/{showcase.work_id}"
        assert node.has_work(showcase.work_id)

        # Held now: straight to the book, no intermediate page.
        _, _, help_page = _request(base, "GET", "/help")
        status, headers, body = _request(
            base, "POST", "/showcase/read",
            {"token": _token(help_page)})
        assert status == 303
        assert headers["Location"] == f"/read/{showcase.work_id}"
        assert "colocando" not in body
    finally:
        server.shutdown()
        server.server_close()


def test_no_name_no_token_and_no_guess_stocks_anything():
    node = Node(name="stocking-doors")
    server, base = serve_reader_in_thread(node)
    try:
        # Another website's form still has no token.
        for path in ("/starter-works", "/showcase/read"):
            status, _, _ = _request(base, "POST", path,
                                    {"token": "invented"})
            assert status == 403
        # And the step door opens for no invented, short, or
        # path-shaped name -- one same plain answer, nothing done.
        for path in ("/stocking/" + "A" * 43,
                     "/stocking/starter",
                     "/stocking/" + "A" * 43 + "/extra",
                     "/stocking/"):
            status, _, gone = _request(base, "GET", path)
            assert status == 400
            assert "Este passo não vale mais" in gone
        assert not node.records and not node.manifests
    finally:
        server.shutdown()
        server.server_close()


def test_steps_expire_and_stay_few():
    reader = Reader(Node(name="stocking-steps"))
    steps = []
    for _ in range(MAX_STOCKING_STEPS + 4):
        page = reader.stocking_page("starter").decode()
        steps.append(_step(page).removeprefix("/stocking/"))
    # Repeated clicks are one consent (hidden clients,
    # 2026-12-24): they all share the first step, so the steps
    # stay not just few but one for the same action.
    assert len(set(steps)) == 1
    # Since 0.42.33 the click claims its own step at once (hidden
    # clients on 0.42.31, hurried F1): no unclaimed step is left
    # waiting for a refresh that may never come -- the name is
    # already spent and the one job is what the clicks share.
    assert len(reader._stocking_steps) == 0
    assert reader.claim_stocking_step(steps[-1]) is None
    assert len(reader._stocking_jobs) == 1
    # An expired step is the same nothing as an invented one.
    with reader._stocking_lock:
        reader._stocking_steps["expired-" + "x" * 32] = (
            "starter", 0.0)
    assert reader.claim_stocking_step("expired-" + "x" * 32) is None
    # The cap still binds when steps for other actions pile up:
    # a new step makes room by dropping the oldest, and the click
    # then claims it, so the pile ends one below the cap.
    import time as _time
    now = _time.monotonic()
    with reader._stocking_lock:
        reader._stocking_steps.clear()
        reader._stocking_jobs.clear()
        for index in range(MAX_STOCKING_STEPS):
            reader._stocking_steps[f"seeded-{index:02d}-" + "x" * 32] = (
                "showcase", now + 600 + index)
    page = reader.stocking_page("starter").decode()
    newest = _step(page).removeprefix("/stocking/")
    assert len(reader._stocking_steps) == MAX_STOCKING_STEPS - 1
    assert "seeded-00-" + "x" * 32 not in reader._stocking_steps
    assert reader.claim_stocking_step(newest) is None


def test_waiting_page_speaks_english_too():
    reader = Reader(Node(name="stocking-english"))
    reader.display.language = "en"
    page = reader.stocking_page("starter").decode()
    assert "putting the starter works on your shelf" in page
    assert "Continue now" in page
    assert "Nothing is downloaded" in page
    gone = reader.stocking_step_gone_page().decode()
    assert "This step no longer counts" in gone


def test_stocking_keeps_removals_and_says_how_many(
        tmp_path, _stocked_template):
    node = _stocked(tmp_path, _stocked_template)
    removed = _classic(node)
    incomplete = _classic(node, skip={removed.work_id})
    node.unpin(removed.work_id)
    del node.manifests[incomplete.work_id]  # real work ahead
    server, base = serve_reader_in_thread(node)
    try:
        _, _, help_page = _request(base, "GET", "/help")
        status, _, waiting = _request(
            base, "POST", "/starter-works",
            {"token": _token(help_page)})
        assert status == 200 and "colocando as obras" in waiting
        status, headers, _ = _land(base, _step(waiting))
        assert status == 303
        assert headers["Location"] == \
            "/shelf?starter=1&kept-removed=1"
        assert node.has_work(incomplete.work_id)
        assert removed.work_id in node.declined
        assert not node.has_work(removed.work_id)
    finally:
        server.shutdown()
        server.server_close()


def test_removed_showcase_comes_back_alone(tmp_path,
                                          _stocked_template):
    node = _stocked(tmp_path, _stocked_template)
    showcase = next(r for r in node.records.values()
                    if r.title == SHOWCASE_TITLE)
    other = _classic(node)
    node.unpin(showcase.work_id)
    node.unpin(other.work_id)
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        status, _, waiting = _request(
            base, "POST", "/showcase/read", {"token": _token(home)})
        assert status == 200 and "colocando este livro" in waiting
        status, headers, _ = _land(base, _step(waiting))
        assert status == 303
        assert headers["Location"] == f"/read/{showcase.work_id}"
        assert node.has_work(showcase.work_id)
        assert other.work_id in node.declined
        assert not node.has_work(other.work_id)
    finally:
        server.shutdown()
        server.server_close()


def _node_with(count, kind=""):
    node = Node()
    for i in range(count):
        node.records[f"r{i}"] = CatalogRecord(
            work_id="cl1-%064x" % i, title=f"Obra {i:04d}",
            author=f"Autor {count - i:04d}", format="txt",
            curator=CURATOR, signature="b" * 128, kind=kind,
            created_at=1700000000 + i)
    return node


def test_books_say_their_order_and_the_pager_tells_the_truth():
    page = Reader(_node_with(125)).home().decode()
    assert "Em cada grupo, os livros estão em ordem alfabética " \
           "por autor, depois por título." in page
    assert "agrupadas por prateleira, depois por autor e título " \
           "(página 1 de 2)." in page
    assert "prateleira, por título (página" not in page
    # And it is the order shown: author first, against title order.
    assert page.index("Autor 0001") < page.index("Autor 0002")
    # A shelf that fits one page still names its order; an empty
    # one names none, having nothing in any order.
    small = Reader(_node_with(3)).home().decode()
    assert "ordem alfabética por autor" in small
    assert "ordem alfabética por autor" not in \
        Reader(Node()).home().decode()
    # Orders asked for by address are named as themselves.
    recent = Reader(_node_with(125)).home(sort="recent").decode()
    assert "As mais recentes primeiro." in recent
    assert "as mais recentes primeiro (página 1 de 2)." in recent
    assert "sort=recent" in recent  # paging keeps the order
    assert "ordem alfabética por autor" not in recent


def test_article_pager_names_each_order_and_keeps_it():
    reader = Reader(_node_with(125, kind="opinion"))
    relevance = reader.home(kind="opinion").decode()
    assert "as mais relevantes primeiro (página 1 de 2)." in relevance
    assert "por título (página" not in relevance
    recent = reader.home(kind="opinion", sort="recent").decode()
    assert "as mais recentes primeiro (página 1 de 2)." in recent
    # Page two of the most recent is still the most recent.
    assert "kind=opinion&amp;sort=recent" in recent
    by_title = reader.home(kind="opinion", sort="title").decode()
    assert "Em ordem alfabética por título." in by_title
    assert "por título (página 1 de 2)." in by_title
    assert "kind=opinion&amp;sort=title" in by_title


def test_removed_page_is_named_for_books_and_articles():
    node = _node_with(1, kind="opinion")
    node.records["book"] = CatalogRecord(
        work_id="cl1-%064x" % 999, title="Um Livro",
        author="Ana Autora", format="txt", curator=CURATOR,
        signature="b" * 128)
    for record in node.records.values():
        node.declined.add(record.work_id)
    reader = Reader(node)
    page = reader.removed_page().decode()
    assert "<h1>Livros e artigos que você removeu</h1>" in page
    assert "Estes livros e artigos estão fora" in page
    assert "Obra 0000" in page and "Um Livro" in page
    assert "Livros que você removeu" not in page
    shelf = reader.home().decode()
    assert "Livros e artigos que você removeu (2)" in shelf
    assert "Livros e artigos que você removeu" in \
        reader.help_page().decode()
    empty = Reader(Node()).removed_page().decode()
    assert "Você não removeu nenhum livro nem artigo." in empty
    reader.display.language = "en"
    english = reader.removed_page().decode()
    assert "<h1>Books and articles you removed</h1>" in english
    assert "These books and articles are off your shelf" in english


def _record(i, title, author="Ana Autora", tags=(), kind="",
            created_at=1700000000):
    return CatalogRecord(
        work_id="cl1-%064x" % (5000 + i), title=title,
        author=author, format="txt", curator=CURATOR,
        signature="b" * 128, kind=kind, tags=list(tags),
        created_at=created_at)


def test_recent_and_relevant_books_have_no_repeated_headings():
    # Groups interleave in these orders; a heading per change
    # repeated the same shelf with its whole count over one book.
    node = Node()
    classic = ("classic", "public-domain")
    for i, (title, tags) in enumerate((
            ("Alfa Classico", classic), ("Beta Rede", ()),
            ("Gama Classico", classic), ("Delta Rede", ()),
            ("Epsilon Classico", classic))):
        node.records[f"g{i}"] = _record(
            i, title, tags=tags, created_at=1700000000 + i)
    reader = Reader(node)
    assert 'class="shelf-group"' in reader.home().decode()
    for sort in ("recent", "relevance"):
        page = reader.home(sort=sort).decode()
        assert 'class="shelf-group"' not in page, sort
        for title in ("Alfa Classico", "Beta Rede", "Gama Classico",
                      "Delta Rede", "Epsilon Classico"):
            assert title in page
    recent = reader.home(sort="recent").decode()
    assert recent.index("Epsilon Classico") < \
        recent.index("Delta Rede") < recent.index("Gama Classico")


def test_alphabetical_order_folds_accents():
    node = Node()
    for i, author in enumerate(
            ("Zeca Prado", "Bruno Lima", "Álvaro Reis")):
        node.records[f"a{i}"] = _record(
            i, f"Livro {i}", author=author)
    page = Reader(node).home().decode()
    assert page.index("Álvaro Reis") < page.index("Bruno Lima") \
        < page.index("Zeca Prado")
    articles = Node()
    for i, title in enumerate(
            ("Zelo Publico", "Banana e Lei", "Águia e Norma")):
        articles.records[f"t{i}"] = _record(
            i, title, kind="opinion")
    page = Reader(articles).home(
        kind="opinion", sort="title").decode()
    assert page.index("Águia e Norma") < page.index("Banana e Lei") \
        < page.index("Zelo Publico")


def test_waiting_pages_stay_calm_and_short():
    # Hidden clients on 0.42.23 (common + hurried, MEDIUM): the
    # stacked waits read as a threat -- "a minute or more" up
    # front. The usual case is a few seconds and is now said
    # first, the slow case without a number to fear.
    reader = Reader(Node())
    for action in ("starter", "showcase"):
        page = reader.stocking_page(action).decode()
        assert "um minuto ou mais" not in page
        assert "avança sozinha" in page
        assert "alguns segundos" in page
        strip = page.split('class="reading-strip">')[1] \
            .split("</p>")[0]
        assert "%" not in strip
    reader.display.language = "en"
    page = reader.stocking_page("starter").decode()
    assert "minute or more" not in page
    assert "few seconds" in page


def test_removing_an_article_says_article():
    node = Node()
    article = _record(1, "Um Artigo Juridico", kind="legal")
    book = _record(2, "Um Livro Qualquer")
    node.records["art"] = article
    node.records["book"] = book
    reader = Reader(node)
    page = reader.remove_page(article.work_id).decode()
    assert "<h1>Remover este artigo?</h1>" in page
    assert "Remover este livro?" not in page
    assert "ficar com este artigo" in page
    assert "clássico que vem com o LIV" not in page
    page = reader.remove_page(book.work_id).decode()
    assert "<h1>Remover este livro?</h1>" in page
    reader.display.language = "en"
    assert "<h1>Remove this article?</h1>" in \
        reader.remove_page(article.work_id).decode()
