"""An article reads on its record, and a like is a reader's.

Hidden clients, 2026-12-18, on the exact published artifact: a
75-byte article just published landed on metadata, progress, and
comments, with its own words only behind Read here; liking your
own article counted as if a reader had; and My articles said
"1 comment" on the card over "0 comments from readers" -- both
true, together a riddle.

The repairs pinned here: a held text article reads on its record
(whole while short, its beginning said as a beginning when long,
never a book, an EPUB/PDF extraction, or invented catalog-only
text); a self-like is refused, an old signed one never counts
anywhere and can still be undone; and the inbox line reconciles
the card's total.
"""

import http.client
import re
from urllib.parse import urlencode

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.display import DisplaySettings
from cypherlibrary.notes import SignedNote
from cypherlibrary.reader import (
    RECORD_ARTICLE_EXCERPT_CHARS, SHORT_ARTICLE_BYTES, Reader)


@pytest.fixture(autouse=True)
def _no_language_pin(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _reader(language="pt-BR", node=None):
    display = DisplaySettings()
    display.language = language
    return Reader(node or Node(name="record"), display=display)


def _article(reader, text, identity=None, **kw):
    return reader.node.add_work(
        text.encode() if isinstance(text, str) else text,
        identity or Identity.generate(),
        title=kw.pop("title", "Artigo de prova"),
        author=kw.pop("author", "Autora de Prova"),
        format=kw.pop("format", "md"), kind=kw.pop("kind", "opinion"),
        license="CC BY 4.0", **kw)


def _old_self_like(node, identity, work_id):
    note = SignedNote(work_id=work_id, text="", kind="like")
    note.sign_with(identity)
    assert node.add_note(note)
    return note


def test_a_short_article_reads_whole_on_its_record():
    reader = _reader()
    record = _article(
        reader, "# Título\n\nA frase **inteira** do artigo curto.\n\n"
                "E o último parágrafo, sem clicar em nada.\n")
    page = reader.work_page(record.work_id).decode()
    assert "<h2>O texto</h2>" in page
    assert "<strong>inteira</strong>" in page
    assert "E o último parágrafo, sem clicar em nada." in page
    # The words before the paperwork, and the social half stays.
    assert page.index("<h2>O texto</h2>") < page.index("Sua leitura")
    assert 'id="notes"' in page
    assert f'href="/read/{record.work_id}"' in page


def test_the_text_on_the_record_is_escaped_like_the_reading():
    reader = _reader()
    hostile = _article(
        reader, 'Palavras <script>alert(1)</script> '
                '<img src="https://example.org/x.png"> e '
                '[clique](javascript:alert(1)).\n', title="Hostil")
    page = reader.work_page(hostile.work_id).decode()
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page
    assert '<img src="https://example.org' not in page
    assert 'href="javascript:' not in page
    plain = _article(reader, "<b>não é negrito</b>\n",
                     title="Texto puro", format="txt")
    page = reader.work_page(plain.work_id).decode()
    assert "&lt;b&gt;não é negrito&lt;/b&gt;" in page
    assert "<b>não é negrito</b>" not in page


def test_a_long_article_shows_its_beginning_said_as_one():
    reader = _reader()
    beginning = "A abertura que a ficha mostra. " * 40
    text = (beginning + "\n\n" + ("meio comprido " * 4000)
            + "\n\nO FIM QUE SÓ A LEITURA INTEIRA MOSTRA.\n")
    assert len(text.encode()) > SHORT_ARTICLE_BYTES
    record = _article(reader, text)
    page = reader.work_page(record.work_id).decode()
    assert "<h2>O começo do texto</h2>" in page
    assert "A abertura que a ficha mostra." in page
    assert "O FIM QUE SÓ A LEITURA INTEIRA MOSTRA" not in page
    assert "Isto é só o começo" in page
    assert "Ler o artigo inteiro aqui" in page
    section = page.split('class="article-record-text"', 1)[1] \
        .split("</section>", 1)[0]
    assert len(section) < RECORD_ARTICLE_EXCERPT_CHARS + 1500
    # The whole reading still holds the end.
    assert "O FIM QUE SÓ A LEITURA INTEIRA MOSTRA" in \
        reader.read_page(record.work_id).decode()


def test_a_heading_link_past_the_cut_leads_into_the_reading():
    reader = _reader()
    text = ("Veja [a conclusão](#conclusao) depois.\n\n"
            + ("palavra " * 6000) + "\n\n## Conclusão\n\nFim.\n")
    record = _article(reader, text)
    page = reader.work_page(record.work_id).decode()
    assert f'href="/read/{record.work_id}#md-conclusao"' in page
    assert 'href="#md-conclusao"' not in page


def test_no_text_is_poured_onto_a_book_or_invented_for_a_catalog():
    reader = _reader()
    book = reader.node.add_work(
        "Um livro curto, capítulo único.\n".encode(),
        Identity.generate(), title="Livro curto", format="txt")
    page = reader.work_page(book.work_id).decode()
    assert "Um livro curto, capítulo único." not in page
    assert "article-record-text" not in page
    # Catalog only: the record travelled, the copy did not.
    origin = Node(name="origin")
    far = origin.add_work("Palavras que não estão aqui.\n".encode(),
                          Identity.generate(), title="Artigo longe",
                          format="md", kind="legal")
    assert reader.node.add_record(far)
    page = reader.work_page(far.work_id).decode()
    assert "Palavras que não estão aqui." not in page
    assert "article-record-text" not in page
    # An EPUB/PDF article keeps the opening its format needs
    # instead of charging extraction to every record visit.
    pdf = _article(reader, b"%PDF-1.7\n% artigo\n",
                   title="Artigo em PDF", format="pdf")
    assert "article-record-text" not in \
        reader.work_page(pdf.work_id).decode()
    # Records claiming a PDF beside the text are read as the PDF:
    # never a second, different reading on the record.
    mixed = _article(reader, "Texto da ficha mista.\n",
                     title="Artigo misto")
    reader.node.add_work(b"Texto da ficha mista.\n",
                         Identity.generate(), title="Artigo misto",
                         format="pdf", kind="opinion")
    assert "article-record-text" not in \
        reader.work_page(mixed.work_id).decode()


def test_a_self_like_is_refused_and_an_old_one_never_counts():
    reader = _reader()
    mine = reader._curator_identity()
    record = _article(reader, "Meu artigo.\n", identity=mine)
    with pytest.raises(ValueError, match="not be a reader"):
        reader.node.publish_like(mine, record.work_id)
    assert reader.node.notes == {}
    # Signed before the rule, or brought by gossip: kept, never
    # counted -- not on the record, not on the card, not in
    # relevance -- and a reader's like still counts beside it.
    _old_self_like(reader.node, mine, record.work_id)
    assert reader.node.likers_for(record.work_id) == set()
    assert reader.node.article_relevance(record) == 0.0
    fan = Identity.generate()
    reader.node.publish_like(fan, record.work_id)
    assert reader.node.likers_for(record.work_id) == {fan.public_key_hex}
    page = reader.work_page(record.work_id).decode()
    assert "<strong>1</strong> curtida" in page
    assert "♥ 1</strong>" in reader.home(kind="opinion").decode()
    # The one button your own article shows undoes the old like.
    assert "Desfazer a sua curtida antiga" in page
    assert "Curtir este artigo" not in page
    assert "não há botão de curtir para você" in page
    assert "nenhum registro assinado é reescrito" in page
    reader.node.publish_like(mine, record.work_id, liked=False)
    assert not reader.node.signed_like(record.work_id,
                                       mine.public_key_hex)
    page = reader.work_page(record.work_id).decode()
    assert f'action="/like/{record.work_id}"' not in page
    assert "<strong>1</strong> curtida" in page


def test_a_reader_still_likes_and_a_cataloguer_is_the_honest_limit():
    reader = _reader()
    theirs = _article(reader, "Artigo de outra pessoa.\n")
    page = reader.work_page(theirs.work_id).decode()
    assert "Curtir este artigo" in page
    # Whoever signed an article record for the work does not
    # count, author or cataloguer: the signed record cannot tell
    # them apart, and a second signer only ever uncounts itself.
    cataloguer = Identity.generate()
    reader.node.add_work(b"Artigo de outra pessoa.\n", cataloguer,
                         title="Artigo de prova", format="md",
                         kind="opinion")
    with pytest.raises(ValueError, match="not be a reader"):
        reader.node.publish_like(cataloguer, theirs.work_id)
    fan = Identity.generate()
    reader.node.publish_like(fan, theirs.work_id)
    assert reader.node.likers_for(theirs.work_id) == {fan.public_key_hex}
    # A book record signed by this shelf (a stocked classic) is
    # not an article, so the article rule never touches it.
    book = reader.node.add_work(
        "Um clássico.\n".encode(), reader._curator_identity(),
        title="Clássico", format="txt")
    reader.node.publish_like(reader._curator_identity(), book.work_id)
    assert len(reader.node.likers_for(book.work_id)) == 1


def test_the_inbox_reconciles_the_card_total():
    reader = _reader()
    mine = reader._curator_identity()
    record = _article(reader, "Meu artigo.\n", identity=mine)
    reader.node.publish_note(mine, record.work_id, "Nota minha.")
    inbox = reader.my_articles_page().decode()
    # The reproduced riddle, gone: one total, named parts.
    assert "1 comentário no total: 0 de leitores, 1 seu." in inbox
    assert "0 comentários de leitores até agora" not in inbox
    reader.node.publish_note(Identity.generate(), record.work_id,
                             "De um leitor.")
    reader.node.publish_note(mine, record.work_id, "Outra minha.")
    inbox = reader.my_articles_page().decode()
    assert "3 comentários no total: 1 de leitores, 2 seus." in inbox
    # Nothing of yours on it: the plain readers line, as before.
    quiet = _article(reader, "Outro artigo meu.\n", identity=mine,
                     title="Artigo quieto")
    assert quiet.work_id != record.work_id
    inbox = reader.my_articles_page().decode()
    assert "0 comentários de leitores até agora." in inbox


def test_over_http_a_forged_self_like_is_a_human_refusal(tmp_path):
    node = Node(name="http-record", path=tmp_path / "shelf")
    reader = _reader(node=node)
    mine = reader._curator_identity()
    record = _article(reader, "Artigo meu, texto na ficha.\n",
                      identity=mine)
    server, base = serve_reader_in_thread(node)
    try:
        def request(method, path, body=None):
            conn = http.client.HTTPConnection(
                base.split("://", 1)[1], timeout=10)
            conn.request(method, path, body=body, headers={
                "Content-Type": "application/x-www-form-urlencoded"}
                if body else {})
            response = conn.getresponse()
            result = response.status, response.read().decode()
            conn.close()
            return result

        status, page = request("GET", f"/work/{record.work_id}")
        assert status == 200
        assert "Artigo meu, texto na ficha." in page
        token = re.search(r'name="token" value="([0-9a-f]+)"',
                          page).group(1)
        # An old tab or a forged form still cannot sign it.
        status, refusal = request(
            "POST", f"/like/{record.work_id}",
            urlencode({"token": token, "liked": "1"}).encode())
        assert status == 400
        assert "não seria curtida de leitor" in refusal
        assert "nada foi assinado" in refusal
        assert node.notes == {}
    finally:
        server.shutdown()
        server.server_close()


def test_the_record_text_speaks_english_too():
    reader = _reader(language="en")
    record = _article(reader, "A short article, whole.\n")
    page = reader.work_page(record.work_id).decode()
    assert "<h2>The text</h2>" in page
    assert "A short article, whole." in page
