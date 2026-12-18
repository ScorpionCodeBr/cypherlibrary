"""Writing with a safety net, and a shelf that knows its writer.

Hidden-client findings (2026-12-18): the Write page had no preview
and no formatting help, one draft silently overwrote another,
publishing a different text cleared the kept draft, a stale form's
403 threw the typed words away, and a person who only writes was
greeted with the empty-shelf onboarding.  The reader still runs no
script (CSP), so there is honestly no autosave while typing --
keeping and previewing are the checkpoints, and the page says so.
"""

import http.client
import json
import re
from urllib.parse import urlencode

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary.drafts import DraftState
from cypherlibrary.reader import Reader


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="writing-shelf", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    yield node, base, tmp_path / "shelf"
    server.shutdown()


def request(base, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1], timeout=15)
    conn.request(method, path, body=body, headers=headers or {})
    response = conn.getresponse()
    result = response.status, dict(response.getheaders()), response.read()
    conn.close()
    return result


def post(base, path, fields):
    return request(
        base, "POST", path, body=urlencode(fields).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"})


def get(base, path):
    status, headers, body = request(base, "GET", path)
    assert status == 200, path
    return headers, body.decode()


def token_of(page):
    match = re.search(r'name="token" value="([0-9a-f]+)"', page)
    assert match
    return match.group(1)


def fields(token, **overrides):
    data = {
        "token": token, "title": "Primeiro texto", "kind": "opinion",
        "author": "Autora de Prova", "language": "pt",
        "license_choice": "CC BY-SA 4.0", "license_custom": "",
        "tags": "", "edition_of": "", "draft_id": "",
        "text": "As palavras do primeiro.\n",
    }
    data.update(overrides)
    return data


def draft_ids(page):
    return re.findall(r'/write\?draft=([0-9a-f]{32})', page)


def hidden_draft_id(page):
    match = re.search(r'name="draft_id" value="([0-9a-f]{32})"', page)
    assert match, "the open draft names itself in the form"
    return match.group(1)


def hidden_draft_stamp(page):
    # The form also names the exact version it was opened from, so
    # a stale tab cannot overwrite newer words (its own tests).
    match = re.search(r'name="draft_stamp" value="([0-9a-f]{64})"', page)
    assert match, "the open draft stamps its version in the form"
    return match.group(1)


def textarea_of(page):
    # The form's own words: the drafts list above it carries a short
    # excerpt of every draft, so "not on the page" is no longer the
    # question -- "not in the form" is.
    match = re.search(
        r'<textarea name="text"[^>]*>(.*?)</textarea>', page, re.S)
    assert match
    return match.group(1)


def test_two_named_drafts_coexist_and_neither_is_silently_overwritten(shelf):
    _, base, path = shelf
    _, page = get(base, "/write")
    token = token_of(page)
    assert post(base, "/write/draft", fields(token))[0] == 303
    # A second text, started blank, is a second draft -- not a
    # silent overwrite of the first.
    _, blank = get(base, "/write?new=1")
    assert "As palavras do primeiro." not in textarea_of(blank)
    assert post(base, "/write/draft", fields(
        token, title="Segundo texto",
        text="As palavras do segundo.\n"))[0] == 303
    _, page = get(base, "/write")
    assert "Your drafts on this machine" in page
    assert "Primeiro texto" in page and "Segundo texto" in page
    assert len(set(draft_ids(page))) == 2
    assert len(DraftState(path).all()) == 2
    # Each opens as itself.
    pages = [get(base, f"/write?draft={i}")[1]
             for i in dict.fromkeys(draft_ids(page))]
    assert any("As palavras do primeiro." in textarea_of(p)
               for p in pages)
    assert any("As palavras do segundo." in textarea_of(p)
               for p in pages)
    # Keeping the open draft updates that draft only.
    first = next(p for p in pages
                 if "As palavras do primeiro." in textarea_of(p))
    assert post(base, "/write/draft", fields(
        token, draft_id=hidden_draft_id(first),
        draft_stamp=hidden_draft_stamp(first),
        text="Primeiro, revisto.\n"))[0] == 303
    texts = {d.values["text"] for d in DraftState(path).all()}
    assert texts == {"Primeiro, revisto.\n", "As palavras do segundo.\n"}
    # And "keep as a new draft" is the explicit other choice.
    assert "Keep as a new draft" in first
    assert post(base, "/write/draft", fields(
        token, draft_id=hidden_draft_id(first), draft_mode="new",
        title="Terceiro", text="Um terceiro.\n"))[0] == 303
    assert len(DraftState(path).all()) == 3
    # An invented draft id opens nothing, overwrites nothing, and
    # is said plainly instead of quietly becoming a new draft.
    _, page = get(base, "/write?draft=" + "ab" * 16)
    assert "Primeiro, revisto." not in textarea_of(page)
    assert "not on this machine" in page
    status, _, body = post(base, "/write/draft", fields(
        token, draft_id="ab" * 16, title="Inventado",
        text="Nao pisa em ninguem.\n"))
    assert status == 400 and "Nao pisa em ninguem." in body.decode()
    assert len(DraftState(path).all()) == 3


def test_publishing_another_text_keeps_the_draft(shelf):
    node, base, path = shelf
    _, page = get(base, "/write")
    token = token_of(page)
    post(base, "/write/draft", fields(token))
    post(base, "/write/draft", fields(
        token, title="Guardado", text="Nao me apague.\n"))
    # Publishing a different text clears neither draft.
    status, _, _ = post(base, "/write", fields(
        token, title="Outro artigo", text="Publicado a parte.\n"))
    assert status == 303 and node.records
    assert len(DraftState(path).all()) == 2
    # Publishing the draft that is open clears exactly that one.
    _, page = get(base, "/write")
    opened = next(
        get(base, f"/write?draft={i}")[1]
        for i in dict.fromkeys(draft_ids(page))
        if "Nao me apague." in textarea_of(
            get(base, f"/write?draft={i}")[1]))
    status, _, _ = post(base, "/write", fields(
        token, title="Guardado", text="Nao me apague, publique.\n",
        draft_id=hidden_draft_id(opened),
        draft_stamp=hidden_draft_stamp(opened)))
    assert status == 303
    remaining = DraftState(path).all()
    assert [d.values["title"] for d in remaining] == ["Primeiro texto"]


def test_preview_renders_the_same_markdown_and_keeps_the_draft(shelf):
    node, base, path = shelf
    _, page = get(base, "/write")
    token = token_of(page)
    assert 'formaction="/write/preview"' in page
    # Formatting help, folded, in words a non-technical writer can copy.
    assert "**bold**" in page and "## " in page and "&gt; " in page
    assert "no autosave while you type" in page
    text = ("## Argumentos\n\nUm **ponto forte** e uma lista:\n\n"
            "- primeiro\n- segundo\n\n"
            "<script>alert(1)</script>\n")
    status, headers, body = post(
        base, "/write/preview", fields(token, text=text))
    page = body.decode()
    assert status == 200
    assert "<strong>ponto forte</strong>" in page
    assert "<li>" in page and "Argumentos" in page
    assert "<script>alert" not in page and "&lt;script&gt;" in page
    assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert "script-src" not in headers["Content-Security-Policy"]
    # The words are still in the form, and previewing kept them on
    # this machine -- a real checkpoint, nothing published.
    assert "**ponto forte**" in page
    assert not node.records
    assert DraftState(path).all()[0].values["text"] == text
    # A stale token previews nothing and keeps nothing new.
    status, _, _ = post(base, "/write/preview",
                        fields("0" * 32, text="Outro.\n"))
    assert status == 403
    assert len(DraftState(path).all()) == 1


def test_stale_form_403_gives_the_typed_words_back(shelf):
    node, base, path = shelf
    _, page = get(base, "/write")
    real_token = token_of(page)
    typed = "Tres horas de artigo <b>sem perder</b> & inteiro.\n"
    status, _, body = post(base, "/write", fields(
        "0" * 32, title="Artigo longo", text=typed))
    page = body.decode()
    assert status == 403
    assert "Tres horas de artigo" in page
    assert "<b>sem perder</b>" not in page  # escaped, never markup
    assert "&lt;b&gt;sem perder" in page
    assert "Artigo longo" in page
    assert 'href="/write"' in page
    # The refusal leaks no live token and changed nothing.
    assert real_token not in page
    assert not node.records and not (path / "drafts.json").exists()


def test_writer_only_shelf_is_not_greeted_as_empty(shelf):
    _, base, _ = shelf
    _, page = get(base, "/write")
    token = token_of(page)
    for number in range(3):
        assert post(base, "/write", fields(
            token, title=f"Artigo {number}",
            text=f"Texto numero {number}.\n"))[0] == 303
    post(base, "/write/draft", fields(
        token, title="Em andamento", text="Ainda nao.\n"))
    _, page = get(base, "/shelf")
    assert "Getting your first works" not in page
    assert "Step 1 of 2" not in page
    assert "this shelf is not empty" in page
    assert '/shelf?kind=opinion' in page
    assert "3" in page and "draft" in page.lower()
    # The starter classics stay a short invitation, not step one.
    assert 'action="/starter-works"' in page


def test_drafts_only_shelf_is_not_empty_and_truly_empty_still_onboards(
        shelf, tmp_path):
    _, base, _ = shelf
    _, page = get(base, "/shelf")
    assert "Getting your first works" in page  # nothing at all: honest
    _, page = get(base, "/write")
    post(base, "/write/draft", fields(token_of(page)))
    _, page = get(base, "/shelf")
    assert "Getting your first works" not in page
    assert "this shelf is not empty" in page


def test_old_draft_file_and_hostile_ids(tmp_path):
    (tmp_path / "drafts.json").write_text(json.dumps([
        {"context": "", "saved_at": 2,
         "values": {"title": "Antigo", "text": "de antes\n"}},
        {"context": "", "saved_at": 3, "draft_id": "../../evil",
         "values": {"title": "Plantado", "text": "id ruim\n"}},
        {"context": "", "saved_at": 4, "draft_id": "ab" * 16,
         "values": {"title": "Bom", "text": "id bom\n"}},
        {"context": "", "saved_at": 5, "draft_id": "ab" * 16,
         "values": {"title": "Duplicado", "text": "mesmo id\n"}},
    ]), encoding="utf-8")
    state = DraftState(tmp_path)
    titles = {d.values["title"] for d in state.all()}
    assert "Antigo" in titles and "Bom" in titles
    assert "Plantado" not in titles
    assert len(state.all()) == 2  # a repeated id is one draft
    assert all(re.fullmatch(r"[0-9a-f]{32}", d.draft_id)
               for d in state.all())


def test_safety_net_words_in_portuguese(tmp_path, monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    reader = Reader(Node(name="pt", path=tmp_path / "shelf"))
    reader.save_draft(fields("", title="Meu rascunho"))
    draft = reader.drafts.all()[0]
    page = reader.write_page(
        values=dict(draft.values, draft_id=draft.draft_id),
        draft_saved_at=draft.saved_at).decode()
    for words in ("Pré-visualizar", "Seus rascunhos nesta máquina",
                  "Começar outro texto", "Guardar como rascunho novo",
                  "não há salvamento automático enquanto você digita",
                  "**negrito**"):
        assert words in page, words
    shelf_page = reader.home().decode()
    assert "esta prateleira não está vazia" in shelf_page
    assert "Suas primeiras obras" not in shelf_page
    assert "Passo 1 de 2" not in shelf_page
