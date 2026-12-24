"""React where you finish reading, and know what signing means.

Hidden clients, 2026-12-18: reading an article offered no like and
no comments (the social half hid on the record page, behind a
progress form for a 103-byte text); a comment is permanent and
replicated with no warning before signing; an article comment asked
for a kind, a review and stars; and an empty comment's error sat at
the end of a long page with no anchor. The article tabs also opened
with a wall of theory, and your own article's record spoke about you
in the third person.
"""

import http.client
import re
from urllib.parse import urlencode

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.display import DisplaySettings
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _no_language_pin(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _reader(language="pt-BR", node=None):
    display = DisplaySettings()
    display.language = language
    return Reader(node or Node(name="react"), display=display)


def _article(reader, text="# Artigo curto\n\nTexto breve.\n",
             identity=None, **kw):
    return reader.node.add_work(
        text.encode(), identity or Identity.generate(),
        title=kw.pop("title", "Artigo curto"), format="md",
        kind="opinion", license="CC BY 4.0", **kw)


def _book(reader):
    return reader.node.add_work(
        "Capítulo um.\n".encode(), Identity.generate(),
        title="Livro", format="txt")


def _request(base, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1], timeout=10)
    conn.request(method, path, body=body, headers=headers or {})
    response = conn.getresponse()
    result = (response.status, dict(response.getheaders()),
              response.read().decode())
    conn.close()
    return result


def _form_fields(page, action):
    form = re.search(
        rf'<form action="{re.escape(action)}"[^>]*>(.*?)</form>',
        page, re.S).group(1)
    return dict(re.findall(
        r'<input type="hidden" name="([^"]+)" value="([^"]*)"', form))


def test_reading_an_article_ends_with_like_and_comments():
    reader = _reader()
    record = _article(reader)
    reader.node.publish_note(Identity.generate(), record.work_id,
                             "Um comentário de leitor.")
    page = reader.read_page(record.work_id).decode()
    assert page.index("Texto breve.") < page.index('class="like-row"')
    assert f'action="/like/{record.work_id}"' in page
    assert f'action="/note/{record.work_id}"' in page
    assert "Um comentário de leitor." in page
    assert 'id="notes"' in page
    # Same token and one submission identity per form as the record.
    for action in (f"/like/{record.work_id}", f"/note/{record.work_id}"):
        fields = _form_fields(page, action)
        assert fields["token"] == reader.form_token
        assert fields["submission_id"]
        assert fields["return_to"] == "read"


def test_short_article_progress_folds_but_the_bookmark_stays():
    reader = _reader()
    record = _article(reader)
    page = reader.read_page(record.work_id).decode()
    assert '<details class="reading-progress">' in page
    assert "Sua leitura" in page
    assert ".comments,.like-row,.reading-progress,.mark-here{display:none!important}" in page
    assert f'action="/progress/{record.work_id}"' in page
    assert 'name="note"' in page  # the bookmark is folded, never lost
    # A long article keeps its progress open, not folded away.
    long_record = _article(
        reader, "# Longo\n\n" + ("palavra " * 9000) + "\n",
        title="Artigo longo")
    long_page = reader.read_page(long_record.work_id).decode()
    assert "<h2>Sua leitura</h2>" in long_page
    # Parts are 60,000 chars now, so this article reads in two
    # parts and its reactions stand at the end of the reading,
    # on the last part -- the same end-of-reading place
    # test_a_long_article_reacts_at_its_end_not_per_part checks.
    last_page = reader.read_page(long_record.work_id,
                                 part=999).decode()
    assert f'action="/note/{long_record.work_id}"' in last_page


def test_a_book_reading_gains_no_social_block():
    reader = _reader()
    record = _book(reader)
    page = reader.read_page(record.work_id).decode()
    assert "<h2>Sua leitura</h2>" in page
    assert f'action="/note/{record.work_id}"' not in page
    assert 'class="like-row"' not in page


def test_every_comment_form_says_it_cannot_be_called_back():
    reader = _reader()
    article = _article(reader)
    book = _book(reader)
    for page in (reader.read_page(article.work_id).decode(),
                 reader.work_page(article.work_id).decode(),
                 reader.work_page(book.work_id).decode()):
        assert "não pode ser chamado de volta" in page
        assert "não há botão de apagar nem de editar" in page
        assert "Before you sign" not in page
    english = _reader("en", node=reader.node)
    assert "cannot be called back" in \
        english.read_page(article.work_id).decode()


def test_article_comment_is_text_and_button_book_keeps_stars():
    reader = _reader()
    article = _article(reader)
    book = _book(reader)
    for page in (reader.read_page(article.work_id).decode(),
                 reader.work_page(article.work_id).decode()):
        box = page[page.index('class="comment-box"'):]
        assert 'name="kind"' not in box
        assert 'name="rating"' not in box
        assert 'name="text"' in box
    book_page = reader.work_page(book.work_id).decode()
    assert 'name="kind"' in book_page and 'name="rating"' in book_page


def test_forged_stars_on_an_article_sign_a_plain_comment():
    # An old tab still carrying the selects must keep working, and a
    # forged review must never sign stars onto an article.
    reader = _reader()
    article = _article(reader)
    reader.add_note(article.work_id, {
        "text": "Com estrela forjada.", "kind": "review",
        "rating": "5", "submission_id": "a" * 32})
    (note,) = reader.node.notes_for(article.work_id)
    assert note.kind == "comment" and note.rating is None
    book = _book(reader)
    reader.add_note(book.work_id, {
        "text": "Resenha.", "kind": "review", "rating": "5",
        "submission_id": "b" * 32})
    (review,) = reader.node.notes_for(book.work_id)
    assert review.kind == "review" and review.rating == 5


def test_comment_and_like_from_reading_return_to_reading(tmp_path):
    node = Node(name="http-react", path=tmp_path / "shelf")
    record = node.add_work(b"# Artigo\n\nTexto.\n", Identity.generate(),
                           title="Artigo", format="md", kind="opinion",
                           license="CC BY 4.0")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, page = _request(base, "GET", f"/read/{record.work_id}")
        note = _form_fields(page, f"/note/{record.work_id}")
        note["text"] = "Lido e comentado aqui."
        status, headers, _ = _request(
            base, "POST", f"/note/{record.work_id}",
            body=urlencode(note),
            headers={"Content-Type":
                     "application/x-www-form-urlencoded"})
        assert status == 303
        assert headers["Location"] == f"/read/{record.work_id}#notes"
        # The same submission resent signs nothing twice.
        _request(base, "POST", f"/note/{record.work_id}",
                 body=urlencode(note),
                 headers={"Content-Type":
                          "application/x-www-form-urlencoded"})
        assert len(node.notes_for(record.work_id)) == 1
        like = _form_fields(page, f"/like/{record.work_id}")
        status, headers, _ = _request(
            base, "POST", f"/like/{record.work_id}",
            body=urlencode(like),
            headers={"Content-Type":
                     "application/x-www-form-urlencoded"})
        assert status == 303
        assert headers["Location"] == f"/read/{record.work_id}#notes"
        # A forged return target never becomes an open redirect.
        note["return_to"] = "https://example.org/elsewhere"
        note["submission_id"] = "c" * 32
        note["text"] = "Outro comentário."
        _, headers, _ = _request(
            base, "POST", f"/note/{record.work_id}",
            body=urlencode(note),
            headers={"Content-Type":
                     "application/x-www-form-urlencoded"})
        assert headers["Location"].startswith(f"/work/{record.work_id}")
    finally:
        server.shutdown()


def test_an_empty_comment_error_is_the_page_you_land_on(tmp_path):
    node = Node(name="http-empty", path=tmp_path / "shelf")
    record = node.add_work(b"# Artigo\n\nTexto.\n", Identity.generate(),
                           title="Artigo", format="md", kind="opinion",
                           license="CC BY 4.0")
    for number in range(6):
        node.publish_note(Identity.generate(), record.work_id,
                          f"Comentário antigo {number}. " * 20)
    server, base = serve_reader_in_thread(node)
    try:
        _, _, page = _request(base, "GET", f"/work/{record.work_id}")
        fields = _form_fields(page, f"/note/{record.work_id}")
        fields["text"] = "   "
        status, _, body = _request(
            base, "POST", f"/note/{record.work_id}",
            body=urlencode(fields),
            headers={"Content-Type":
                     "application/x-www-form-urlencoded"})
        assert status == 400
        # Visible without scrolling: the error and its form are the
        # page, not the tail of the record and its comment list.
        assert 'id="notes-error"' in body
        assert body.index('id="notes-error"') - body.index("<main") < 3000
        assert "Comentário antigo 0" not in body
        assert f'action="/note/{record.work_id}"' in body
        assert f'href="/work/{record.work_id}"' in body
        assert node.comment_count(record.work_id) == 6
    finally:
        server.shutdown()


def test_article_tabs_fold_the_theory():
    reader = _reader()
    _article(reader)
    page = reader.home(kind="opinion").decode()
    assert "Como isto funciona" in page
    theory = page.index("A relevância conta")
    assert page.rindex("<details", 0, theory) > page.index("sort-links")
    assert theory < page.index("</details>", theory)
    assert page.index("Artigos viajam como livros") < \
        page.index("</details>", theory)
    assert "How this works" not in page


def test_your_own_article_record_speaks_to_you():
    reader = _reader()
    mine = _article(reader, identity=reader._curator_identity())
    page = reader.work_page(mine.work_id).decode()
    assert "Este artigo é seu" in page
    assert "você (esta prateleira)" in page
    assert "se só o autor segura" not in page
    assert "seguir o autor" not in page
    theirs = _article(reader, "# Outro\n\nTexto.\n", title="De outra",
                      author="Autora")
    other = reader.work_page(theirs.work_id).decode()
    assert "Este artigo é seu" not in other


def test_a_long_article_reacts_at_its_end_not_per_part(monkeypatch):
    from cypherlibrary import reader as reader_module
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 2000)
    reader = _reader()
    record = _article(
        reader, "# Longo\n\n" + "\n\n".join(
            f"Parágrafo {n} " + "palavra " * 60 for n in range(30))
        + "\n", title="Em partes")
    first = reader.read_page(record.work_id, part=1).decode()
    assert f'action="/note/{record.work_id}"' not in first
    assert "estão no fim da leitura" in first
    assert "<h2>Sua leitura</h2>" in first
    last = reader.read_page(record.work_id, part=999).decode()
    assert f'action="/note/{record.work_id}"' in last
    fields = _form_fields(last, f"/note/{record.work_id}")
    assert int(fields["return_part"]) > 1
