"""A new edition of an article keeps the article.

Reproduced on the published 0.4.11 as a user: publishing a legal
article, then opening "Publish a new edition", gave a form set to
"a book or other work" with an empty text box -- the kind and the
text (and the stated license) were left behind, so revising an
article silently turned it into a book written from nothing. The
Portuguese write form also never prefilled the author (the field
name was looked up translated), and a blank author was signed as
empty, shown as an unknown author, instead of being asked for.
"""

import http.client
import re
from urllib.parse import urlencode

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.reader import Reader

TEXT = "# Sobre a prova\n\nTexto original. <b>nunca html</b>\n"


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


def _publish(reader, **overrides):
    fields = {
        "title": "Sobre a prova", "author": "Autora de Prova",
        "language": "pt", "kind": "legal",
        "license_choice": "CC BY-SA 4.0", "license_custom": "",
        "tags": "prova, direito", "edition_of": "", "text": TEXT,
    }
    fields.update(overrides)
    return reader.publish_text(fields)


def _request(base, method, path, fields=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1], timeout=10)
    body = urlencode(fields).encode() if fields is not None else None
    conn.request(method, path, body=body, headers={
        "Content-Type": "application/x-www-form-urlencoded"})
    response = conn.getresponse()
    result = (response.status, dict(response.getheaders()),
              response.read().decode())
    conn.close()
    return result


def test_portuguese_form_asks_a_pen_name_in_portuguese():
    # The field is found in Portuguese (the old bug) -- and what a
    # fresh form carries is no longer the raw curator hash, which
    # whoever just clicked Publish used to be signed as.  The pen
    # name is asked once and remembered from published works.
    reader = Reader(Node(name="writer"))
    page = reader.write_page().decode()
    assert re.search(r'name="author"[^>]*value=""', page)
    assert "nome de pena" in page and "curator-" not in page


def test_blank_author_is_asked_for_and_nothing_is_signed():
    node = Node(name="writer")
    reader = Reader(node)
    with pytest.raises(ValueError, match="quem é o autor"):
        _publish(reader, author="   ")
    assert not node.records


def test_blank_author_over_http_keeps_everything_typed(tmp_path):
    node = Node(name="writer", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, form = _request(base, "GET", "/write")
        token = re.search(r'name="token" value="([^"]+)"', form).group(1)
        status, _, page = _request(base, "POST", "/write", {
            "token": token, "title": "Sobre a prova", "author": "",
            "language": "pt", "kind": "legal",
            "license_choice": "CC BY-SA 4.0", "license_custom": "",
            "tags": "prova", "edition_of": "", "text": TEXT})
        assert status == 400
        assert "quem é o autor" in page
        assert "Texto original." in page
        assert 'value="Sobre a prova"' in page
        assert re.search(r'value="legal" selected', page)
        assert not node.records
    finally:
        server.shutdown()


def test_new_edition_form_keeps_kind_text_and_license(tmp_path):
    node = Node(name="writer", path=tmp_path / "shelf")
    reader = Reader(node)
    work_id, _ = _publish(reader)
    server, base = serve_reader_in_thread(node)
    try:
        status, _, form = _request(
            base, "GET", f"/write?edition_of={work_id}")
        assert status == 200
        assert re.search(r'value="legal" selected', form)
        assert not re.search(r'value="" selected', form)
        # The current text is there to revise, escaped as words.
        assert "Texto original." in form
        assert "&lt;b&gt;nunca html&lt;/b&gt;" in form
        assert "<b>nunca html</b>" not in form
        assert re.search(r'value="CC BY-SA 4\.0" selected', form)
        assert 'value="Autora de Prova"' in form
        # Publishing the revision the form offered keeps the kind,
        # links the edition, and leaves the old one standing.
        token = re.search(r'name="token" value="([^"]+)"', form).group(1)
        status, headers, _ = _request(base, "POST", "/write", {
            "token": token, "title": "Sobre a prova",
            "author": "Autora de Prova", "language": "pt",
            "kind": "legal", "license_choice": "CC BY-SA 4.0",
            "license_custom": "", "tags": "prova, direito",
            "edition_of": work_id,
            "text": TEXT + "\nParágrafo novo da revisão.\n"})
        assert status == 303
        new_id = headers["Location"].split("/work/")[1].split("?")[0]
        new = node.records_for(new_id)[0]
        assert new.kind == "legal" and new.edition_of == work_id
        assert new.verify()
        old = node.records_for(work_id)[0]
        assert old.kind == "legal" and old.verify()
        assert node.get_work(work_id).decode() == TEXT
        status, _, legal = _request(base, "GET", "/shelf?kind=legal")
        assert "Sobre a prova" in legal
    finally:
        server.shutdown()


def test_custom_license_and_other_keys_article_are_carried_honestly():
    node = Node(name="shelf")
    other = Identity.generate()
    record = node.add_work(
        TEXT.encode(), other, title="De outra chave", author="Outra",
        language="pt", license="Licença própria declarada",
        format="md", kind="academic")
    reader = Reader(node)
    values, notice = reader.edition_form_values(record.work_id)
    assert values["kind"] == "academic"
    assert values["text"] == TEXT
    assert values["license_custom"] == "Licença própria declarada"
    assert values["author"] == "Outra"
    assert notice == ""


def test_a_work_whose_text_cannot_come_says_so_and_keeps_its_kind():
    node = Node(name="shelf")
    identity = Identity.generate()
    record = node.add_work(
        b"%PDF-1.4 not really", identity, title="Artigo em PDF",
        author="Autora", language="pt", license="CC BY 4.0",
        format="pdf", kind="legal")
    reader = Reader(node)
    values, notice = reader.edition_form_values(record.work_id)
    assert values["kind"] == "legal"
    assert "text" not in values
    page = reader.write_page(values=values, notice=notice).decode()
    assert "não conseguiu trazer o texto" in page
    assert re.search(r'value="legal" selected', page)


def test_unchanged_edition_text_is_still_refused_plainly():
    node = Node(name="writer")
    reader = Reader(node)
    work_id, _ = _publish(reader)
    with pytest.raises(ValueError, match="idêntico"):
        _publish(reader, edition_of=work_id)
