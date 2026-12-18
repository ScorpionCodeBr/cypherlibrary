"""The conflict page offers only what works, and the rescue button
never makes twins.

Hidden-client findings (2026-12-18): the 409 page kept the stale
stamp and offered Publish, Keep, and Preview before the one button
that works -- the first three always answered the same 409, so a
hurried person looped -- and it showed nothing to compare the two
versions by.  Worse, ``draft_mode=new`` walked straight past the
exact-duplicate guard the ordinary save has: a double click made
two copies and four concurrent clicks made four, listed by title
and minute alone, indistinguishable.  These tests hold the repairs
over real HTTP: a choice page with only working actions and both
versions side by side, one draft however often the same rescue is
sent, and a drafts list a person can tell apart.
"""

import datetime
import http.client
import re
import threading
from urllib.parse import urlencode

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary.drafts import DraftState
from cypherlibrary.reader import Reader


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="conflict-shelf", path=tmp_path / "shelf")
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
    status, _, body = request(base, "GET", path)
    assert status == 200, path
    return body.decode()


def hidden(page, name):
    match = re.search(rf'name="{name}" value="([^"]*)"', page)
    assert match, name
    return match.group(1)


def fields(token, **overrides):
    data = {
        "token": token, "title": "Texto em curso", "kind": "legal",
        "author": "Autora de Prova", "language": "pt",
        "license_choice": "CC BY-SA 4.0", "license_custom": "",
        "tags": "", "edition_of": "", "draft_id": "",
        "text": "VERSAO-ORIGINAL\n",
    }
    data.update(overrides)
    return data


def open_draft(base):
    """Keep one draft and reopen it; (token, draft_id, stamp)."""
    token = hidden(get(base, "/write"), "token")
    assert post(base, "/write/draft", fields(token))[0] == 303
    page = get(base, "/write")
    return token, hidden(page, "draft_id"), hidden(page, "draft_stamp")


def stale_conflict(base, sent=None, kept=None):
    """Tab A moves the draft on; tab B sends its old page.  Returns
    (token, draft_id, stamp, page) with the 409 already asserted."""
    token, draft_id, stamp = open_draft(base)
    assert post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp=stamp,
        **(kept or {"title": "Titulo Guardado",
                    "text": "VERSAO-NOVA quatro palavras aqui\n"})))[0] == 303
    status, _, body = post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp=stamp,
        **(sent or {"title": "Titulo Enviado",
                    "text": "PALAVRAS-ENVIADAS sao sete palavras "
                            "nesta versao toda\n"})))
    assert status == 409
    return token, draft_id, stamp, body.decode()


DEAD_BUTTONS = ("Publish on my shelf", "Keep a draft on this machine",
                "Preview (also keeps the draft)")


def test_conflict_offers_only_actions_that_work(shelf):
    node, base, path = shelf
    token, draft_id, stamp, page = stale_conflict(
        base, sent={
            "title": "Titulo Enviado", "author": "Autora Marcadora",
            "license_custom": "Licenca Propria Marcadora",
            "tags": "direito, resgate",
            "text": "PALAVRAS-ENVIADAS sao sete palavras nesta "
                    "versao toda\n"})
    # The three buttons that could only answer the same 409 are gone,
    # and so is every other way to walk off with the words unsaved
    # (the drafts list, a blank text) -- the choice is the page.
    for dead in DEAD_BUTTONS:
        assert dead not in page, dead
    assert "Your drafts on this machine" not in page
    assert "Start another text" not in page
    assert "Discard draft" not in page
    # Every submit button left does the one safe thing, the form
    # itself posts there too (Enter in a field rescues, never loops
    # or publishes), and the rescue stands out and takes the focus:
    # an accidental Enter keeps both versions, it loses nothing.
    buttons = re.findall(r"<button\b[^>]*>([^<]*)</button>", page)
    assert buttons and set(buttons) == {"Keep as a new draft"}, buttons
    primary = re.search(
        r'<button class="primary" type="submit"[^>]*'
        r'name="draft_mode" value="new"[^>]*autofocus[^>]*>'
        r"Keep as a new draft</button>", page)
    assert primary, "the rescue is highlighted and focused"
    assert '<form id="write-form" action="/write/draft" ' \
           'method="post">' in page
    assert 'form="write-form"' in primary.group(0)
    assert '<input type="hidden" name="draft_mode" value="new">' in page
    # Letting go is offered in words that say what it costs, and it
    # is the one link to the newer version.
    assert f'<a href="/write?draft={draft_id}">' in page
    assert "Let go of the words you just sent" in page
    # A person -- and a screen reader, and the window title -- can
    # tell at once that this page is a choice, not the plain form.
    assert 'role="alert"' in page
    title = re.search(r"<title>([^<]*)</title>", page).group(1)
    assert "two versions" in title, title
    # Nothing was overwritten or published, and the submitted words
    # and metadata are whole in the form, ready to keep or change.
    assert not node.records
    kept = DraftState(path).all()
    assert [d.values["text"] for d in kept] == [
        "VERSAO-NOVA quatro palavras aqui\n"]
    textarea = re.search(
        r'<textarea name="text"[^>]*>(.*?)</textarea>', page, re.S)
    assert "PALAVRAS-ENVIADAS sao sete palavras nesta versao toda" \
        in textarea.group(1)
    for marker in ("Titulo Enviado", "Autora Marcadora",
                   "Licenca Propria Marcadora", "direito, resgate",
                   'value="legal" selected'):
        assert marker in page, marker
    # And the offered action really works: both versions stay, and
    # the answer opens the rescued draft itself, not whichever
    # draft happens to be newest.
    status, headers, _ = post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp=stamp, draft_mode="new",
        title="Titulo Enviado", author="Autora Marcadora",
        license_custom="Licenca Propria Marcadora",
        tags="direito, resgate",
        text="PALAVRAS-ENVIADAS sao sete palavras nesta versao toda\n"))
    assert status == 303
    rescued = next(d for d in DraftState(path).all()
                   if d.values["title"] == "Titulo Enviado")
    assert headers["Location"] == f"/write?draft={rescued.draft_id}"
    assert len(DraftState(path).all()) == 2


def test_conflict_shows_both_versions_to_choose_between(shelf):
    _, base, path = shelf
    _, _, _, page = stale_conflict(base)
    sent = page[page.index("<h3>The words you just sent</h3>"):
                page.index("<h3>The newer version, kept on this machine</h3>")]
    kept = page[page.index(
        "<h3>The newer version, kept on this machine</h3>"):]
    kept = kept[:kept.index("Keep as a new draft")]
    # Title, moment, word count, and excerpt on both sides -- the
    # counts are the real ones, and the kept moment is the draft's
    # own, seconds and all, so two versions of one minute differ.
    assert "Titulo Enviado" in sent
    assert "PALAVRAS-ENVIADAS sao sete palavras" in sent
    assert "7 words" in sent and "not kept yet" in sent
    assert re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", sent)
    assert "Titulo Guardado" in kept
    assert "VERSAO-NOVA quatro palavras aqui" in kept
    assert "4 words" in kept
    saved_at = DraftState(path).all()[0].saved_at
    moment = datetime.datetime.fromtimestamp(saved_at).strftime(
        "%Y-%m-%d %H:%M:%S")
    assert moment in kept


def test_stale_preview_and_publish_meet_the_same_choice(shelf):
    node, base, path = shelf
    token, draft_id, stamp = open_draft(base)
    assert post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp=stamp,
        text="VERSAO-NOVA\n"))[0] == 303
    for action in ("/write/preview", "/write"):
        status, _, body = post(base, action, fields(
            token, draft_id=draft_id, draft_stamp=stamp,
            text="VELHA-QUE-NAO-PODE-SUMIR\n"))
        page = body.decode()
        assert status == 409, action
        for dead in DEAD_BUTTONS:
            assert dead not in page, (action, dead)
        assert "Keep as a new draft" in page
        assert "VELHA-QUE-NAO-PODE-SUMIR" in page
    assert not node.records
    assert [d.values["text"] for d in DraftState(path).all()] == [
        "VERSAO-NOVA\n"]


def test_keep_as_new_sent_twice_or_four_times_at_once_is_one_draft(shelf):
    _, base, path = shelf
    token, draft_id, stamp = open_draft(base)
    rescue = fields(
        token, draft_id=draft_id, draft_stamp=stamp, draft_mode="new",
        title="Concorrente", text="O resgate enviado sem parar.\n")
    # The double click: the same rescue twice is one draft, and both
    # answers open that same draft.
    first = post(base, "/write/draft", rescue)
    second = post(base, "/write/draft", rescue)
    assert first[0] == second[0] == 303
    assert first[1]["Location"] == second[1]["Location"]
    assert len(DraftState(path).all()) == 2
    # Four at once, a text this machine has never seen: still one,
    # because the guard runs under the drafts lock, not before it.
    answers = []

    def click():
        answers.append(post(base, "/write/draft", fields(
            token, draft_id=draft_id, draft_stamp=stamp,
            draft_mode="new", title="Ao Mesmo Tempo",
            text="Quatro cliques, um rascunho.\n")))

    threads = [threading.Thread(target=click) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert [a[0] for a in answers] == [303] * 4
    assert len({a[1]["Location"] for a in answers}) == 1
    assert len(DraftState(path).all()) == 3
    # A different text kept as new is a new draft, as asked -- the
    # guard is of the exact form, never of the title or the wish.
    assert post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp=stamp, draft_mode="new",
        title="Concorrente", text="Outro texto, mesmo titulo.\n"))[0] == 303
    assert len(DraftState(path).all()) == 4
    # And the exact form of an older draft comes back to that draft
    # itself, even with newer drafts in between.
    original = next(d for d in DraftState(path).all()
                    if d.values["text"] == "VERSAO-ORIGINAL\n")
    status, headers, _ = post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp=stamp, draft_mode="new"))
    assert status == 303
    assert headers["Location"] == f"/write?draft={original.draft_id}"
    assert len(DraftState(path).all()) == 4


def test_drafts_list_tells_twins_apart(shelf):
    _, base, _ = shelf
    token = hidden(get(base, "/write"), "token")
    long_text = ("INICIO-MARCADOR " + "palavra " * 60 + "MEIO-SECRETO "
                 + "outra " * 60 + "FIM-MARCADOR\n")
    for title, text in (
            ("Concorrente", "PRIMEIRA-VERSAO com cinco palavras aqui\n"),
            ("Concorrente", "SEGUNDA-VERSAO\n"),
            ("Longo", long_text),
            ("So Titulo", "")):
        assert post(base, "/write/draft", fields(
            token, title=title, text=text))[0] == 303
    # A blank form, so every word below is the list speaking.
    page = get(base, "/write?new=1")
    listing = page[page.index("Your drafts on this machine"):
                   page.index("Start another text")]
    # Same title, same minute: the excerpt and the count differ, the
    # singular agrees, and a title with no words yet says so.
    assert "PRIMEIRA-VERSAO com cinco palavras aqui" in listing
    assert "5 words" in listing
    assert "SEGUNDA-VERSAO" in listing
    assert "1 word" in listing and "1 words" not in listing
    assert "0 words" in listing and "No words yet." in listing
    # A long draft is an excerpt, not the draft: how it starts and
    # how it ends, never the middle poured onto the page.
    assert "INICIO-MARCADOR" in listing and "FIM-MARCADOR" in listing
    assert "MEIO-SECRETO" not in page
    assert "123 words" in listing


def test_excerpts_are_words_never_markup_or_direction_tricks(shelf):
    _, base, _ = shelf
    _, _, _, page = stale_conflict(
        base,
        kept={"title": "<script>alert(1)</script>",
              "text": "<script>alert(2)</script> guardado\n"},
        sent={"title": "Enviado",
              "text": "<img src=x onerror=alert(3)> ‮enviado\n"})
    assert "<script>alert" not in page and "<img src=x" not in page
    comparison = page[page.index("<h3>The words you just sent</h3>"):
                      page.index('class="primary"')]
    assert "&lt;script&gt;alert(2)" in comparison
    assert "&lt;img src=x onerror=alert(3)&gt;" in comparison
    # A direction override in someone's words does not get to
    # rearrange LIV's own page; the words in the form stay whole.
    assert "‮" not in comparison
    assert "‮" in page[page.index("<textarea"):]
    # The list escapes its excerpts the same way.
    listing = get(base, "/write?new=1")
    listing = listing[listing.index("Your drafts on this machine"):
                      listing.index("Start another text")]
    assert "<script>alert" not in listing
    assert "&lt;script&gt;alert(2)" in listing


def test_choice_and_list_in_portuguese(tmp_path, monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    reader = Reader(Node(name="pt", path=tmp_path / "shelf"))
    draft = reader.save_draft(fields(
        "", title="Titulo Guardado", text="VERSAO-NOVA quatro "
        "palavras aqui\n"))
    page = reader.write_page(
        error="conflito",
        values=fields("", draft_id=draft.draft_id, draft_stamp="velho",
                      title="Titulo Enviado",
                      text="PALAVRAS-ENVIADAS sao sete palavras "
                           "nesta versao toda\n"),
        conflict=draft).decode()
    for words in ("Guardar como rascunho novo", "versão mais nova",
                  "As palavras que você acabou de enviar",
                  "7 palavras", "4 palavras", "ainda não guardadas",
                  "Abrir mão das palavras"):
        assert words in page, words
    for dead in ("Publicar na minha prateleira",
                 "Guardar rascunho nesta máquina",
                 "Pré-visualizar (também guarda o rascunho)"):
        assert dead not in page, dead
    title = re.search(r"<title>([^<]*)</title>", page).group(1)
    assert "duas versões" in title, title
    # The ordinary page keeps its buttons and lists the draft with
    # its excerpt and count, in Portuguese.
    page = reader.write_page().decode()
    assert "Publicar na minha prateleira" in page
    assert "VERSAO-NOVA quatro palavras aqui" in page
    assert "4 palavras" in page
