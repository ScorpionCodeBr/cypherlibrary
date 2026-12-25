"""Local writing drafts and one-comment-per-submission.

Hidden-client findings (2026-12-17): the Write page had exactly one
exit -- publish -- so closing the window lost up to a million
characters of unpublished work; and a comment form carried no
submission identity, so a double click signed two identical notes
that then replicated. The fixes stay server-side and script-free
(the reader CSP allows no script): an explicit draft kept only on
this machine, and a per-rendering submission id the server honors
before signing.
"""

import http.client
import json
import re
import threading
from urllib.parse import quote, urlencode

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.backup import create_backup, restore_backup
from cypherlibrary.bundle import export_bundle
from cypherlibrary.drafts import MAX_DRAFT_TEXT_CHARS, DraftState
from cypherlibrary.reader import MAX_WRITE_TEXT_CHARS, Reader
from cypherlibrary.work import work_id_for

CANARY = "canary-unpublished-words-7f3a"
TEXT = "# Capítulo um\n\nEra uma vez uma biblioteca guardada por todos.\n"


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="draft-shelf", path=tmp_path / "shelf")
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


def token_of(page: str) -> str:
    match = re.search(r'name="token" value="([0-9a-f]+)"', page)
    assert match
    return match.group(1)


def write_fields(token, **overrides):
    fields = {
        "token": token, "title": "", "kind": "legal",
        "author": "Autora de Prova", "language": "pt",
        "license_choice": "CC BY-SA 4.0", "license_custom": "",
        "tags": "direito, rascunho", "edition_of": "",
        "text": f"Texto ainda sem título. {CANARY}\n",
    }
    fields.update(overrides)
    return fields


def get_write(base, suffix=""):
    status, headers, body = request(base, "GET", "/write" + suffix)
    assert status == 200
    return headers, body.decode()


def textarea_of(page):
    # The form's own words: the drafts list above it carries a short
    # excerpt of every draft, so "not on the page" is no longer the
    # question -- "not in the form" is.
    match = re.search(
        r'<textarea name="text"[^>]*>(.*?)</textarea>', page, re.S)
    assert match
    return match.group(1)


def publish(base, token, **overrides):
    fields = write_fields(
        token, title="A Biblioteca de Todos", kind="", text=TEXT)
    fields.update(overrides)
    return post(base, "/write", fields)


# -- (5) the local draft ----------------------------------------------

def test_draft_button_and_untitled_draft_survives_a_restart(shelf):
    node, base, path = shelf
    _, page = get_write(base)
    assert 'formaction="/write/draft"' in page
    assert "Keep a draft on this machine" in page
    assert "<script" not in page.lower()
    token = token_of(page)
    # No title: publication would refuse, a draft must not.
    status, headers, _ = post(base, "/write/draft", write_fields(token))
    # The answer opens the draft it kept, by name.
    assert status == 303 and headers["Location"] == \
        f"/write?draft={DraftState(path).all()[0].draft_id}"
    assert not node.records  # nothing was published or signed
    _, page = get_write(base)
    assert CANARY in page
    assert "Draft kept on this machine" in page
    assert "not published yet" in page
    assert "Discard draft" in page
    assert 'value="legal" selected' in page
    assert 'value="CC BY-SA 4.0" checked' in page
    assert 'value="direito, rascunho"' in page
    assert 'value="Autora de Prova"' in page
    # A fresh node and reader over the same folder (the app closed
    # and opened again) restore every field from disk.
    again = Reader(Node(name="draft-shelf", path=path))
    draft = again.drafts.get("")
    assert draft is not None and draft.saved_at > 0
    assert draft.values["text"] == f"Texto ainda sem título. {CANARY}\n"
    assert draft.values["kind"] == "legal"
    assert draft.values["title"] == ""


def test_draft_never_leaves_the_machine(shelf, tmp_path):
    node, base, _ = shelf
    _, page = get_write(base)
    token = token_of(page)
    publish(base, token)  # a real work, so sync/bundle carry something
    post(base, "/write/draft", write_fields(token))
    other = Node(name="second", path=tmp_path / "second")
    other.sync_from(node)
    assert other.records  # the published work travelled
    for haystack in (
            export_bundle(node).decode("utf-8", "replace"),
            json.dumps([r.to_dict() for r in other.records.values()]),
            json.dumps([n.to_dict() for n in other.notes.values()])):
        assert CANARY not in haystack
    for suffix in ("", "&full=1"):
        status, _, body = request(
            base, "GET", f"/search?q={quote(CANARY)}{suffix}")
        assert status == 200
        # The query itself is echoed in the search box; what must
        # not appear is a result carrying the draft.
        assert "Texto ainda sem" not in body.decode()


def test_publishing_clears_the_draft_and_errors_keep_it(shelf):
    node, base, _ = shelf
    _, page = get_write(base)
    token = token_of(page)
    post(base, "/write/draft", write_fields(
        token, title="A Biblioteca de Todos", kind="", text=TEXT))
    # A refused publication (no author) keeps the draft.
    status, _, _ = publish(base, token, author="")
    assert status == 400
    _, page = get_write(base)
    assert "Draft kept on this machine" in page
    # Publishing for real clears it.
    status, _, _ = publish(base, token)
    assert status == 303
    _, page = get_write(base)
    assert "Draft kept on this machine" not in page
    assert "Era uma vez" not in page
    # So does the "already on your shelf" answer.
    post(base, "/write/draft", write_fields(
        token, title="A Biblioteca de Todos", kind="", text=TEXT))
    status, headers, _ = publish(base, token)
    assert status == 303 and "already=1" in headers["Location"]
    _, page = get_write(base)
    assert "Draft kept on this machine" not in page


def test_edition_draft_never_steps_on_the_new_work_draft(shelf):
    _, base, _ = shelf
    _, page = get_write(base)
    token = token_of(page)
    _, headers, _ = publish(base, token)
    work_id = headers["Location"].split("/")[2].split("?")[0]
    post(base, "/write/draft", write_fields(token, text="Obra nova.\n"))
    status, headers, _ = post(base, "/write/draft", write_fields(
        token, text="Revisão em curso.\n", edition_of=work_id))
    assert status == 303
    # The answer opens the revision draft it kept, by name -- and
    # that page's form holds the revision, edition link and all.
    assert re.fullmatch(r"/write\?draft=[0-9a-f]{32}",
                        headers["Location"])
    _, page = get_write(base, headers["Location"][len("/write"):])
    assert "Revisão em curso." in textarea_of(page)
    assert f'value="{work_id}"' in page
    _, page = get_write(base)
    assert "Obra nova." in textarea_of(page)
    assert "Revisão em curso." not in textarea_of(page)
    _, page = get_write(base, f"?edition_of={work_id}")
    # The kept revision wins over prefilling from the old edition.
    assert "Revisão em curso." in textarea_of(page)
    assert "Obra nova." not in textarea_of(page)
    # Discarding asks first -- the draft is the only copy -- and
    # discarding one leaves the other.
    status, _, body = post(base, "/write/draft-discard",
                           {"token": token, "edition_of": work_id})
    assert status == 200
    assert "cannot be undone" in body.decode()
    assert "Revisão em curso." in body.decode()
    _, page = get_write(base, f"?edition_of={work_id}")
    assert "Revisão em curso." in page  # asking discarded nothing
    status, _, _ = post(base, "/write/draft-discard",
                        {"token": token, "edition_of": work_id,
                         "confirm": "1"})
    assert status == 303
    _, page = get_write(base, f"?edition_of={work_id}")
    assert "Revisão em curso." not in page
    _, page = get_write(base)
    assert "Obra nova." in page


def test_corrupt_draft_file_opens_empty_with_a_warning(shelf, tmp_path):
    node, base, path = shelf
    _, page = get_write(base)
    publish(base, token_of(page))
    (path / "drafts.json").write_text("{not json", encoding="utf-8")
    reader = Reader(Node(name="draft-shelf", path=path))
    assert reader.node.records  # the shelf itself is intact
    page = reader.write_page(
        draft_corrupt=reader.drafts.load_error).decode()
    assert "could not be read" in page
    # And keeping a new draft works again over the damaged file.
    reader.save_draft(write_fields(""))
    assert Reader(Node(name="x", path=path)).drafts.get("") is not None


def test_draft_at_the_cap_whole_and_over_the_cap_refused(shelf, tmp_path):
    assert MAX_DRAFT_TEXT_CHARS == MAX_WRITE_TEXT_CHARS
    state = DraftState(tmp_path)
    whole = "á" * MAX_DRAFT_TEXT_CHARS
    state.save({"text": whole})
    assert DraftState(tmp_path).get("").values["text"] == whole
    with pytest.raises(ValueError):
        state.save({"text": whole + "x"})
    assert DraftState(tmp_path).get("").values["text"] == whole
    # Through the form the writer gets the refusal and their text.
    _, base, _ = shelf
    _, page = get_write(base)
    token = token_of(page)
    status, _, body = post(base, "/write/draft", write_fields(
        token, text="a" * (MAX_WRITE_TEXT_CHARS + 1)))
    assert status == 400
    assert "nothing was kept" in body.decode()
    assert "a" * 1000 in body.decode()  # the text came back, uncut


def test_draft_token_xss_traversal_and_symlink(shelf, tmp_path):
    node, base, path = shelf
    _, page = get_write(base)
    token = token_of(page)
    status, _, _ = post(base, "/write/draft",
                        write_fields("0" * 32))
    assert status == 403 and not (path / "drafts.json").exists()
    status, _, _ = post(base, "/write/draft-discard",
                        {"token": "0" * 32, "edition_of": ""})
    assert status == 403
    # A path is not a work ID, and no file lands outside the shelf.
    status, _, body = post(base, "/write/draft", write_fields(
        token, edition_of="../../evil"))
    assert status == 400
    assert not (tmp_path / "evil").exists()
    assert not (path / "drafts.json").exists()
    # Markup in a draft is words, never elements; CSP unchanged.
    post(base, "/write/draft", write_fields(
        token, title="<script>alert(1)</script>",
        text="<img src=x onerror=alert(1)>\n"))
    headers, page = get_write(base)
    assert "<script>alert" not in page and "<img src=x" not in page
    assert "&lt;script&gt;" in page
    assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert "script-src" not in headers["Content-Security-Policy"]
    # A symlink planted at drafts.json is refused unfollowed, and
    # the next save replaces the link, never its target.
    target = tmp_path / "elsewhere.json"
    target.write_text("[]", encoding="utf-8")
    (path / "drafts.json").unlink()
    (path / "drafts.json").symlink_to(target)
    state = DraftState(path)
    assert state.load_error and state.get("") is None
    state.save({"text": "depois do link\n"})
    assert target.read_text() == "[]"
    assert not (path / "drafts.json").is_symlink()
    # Hostile entries are skipped one by one, good ones kept.
    (path / "drafts.json").write_text(json.dumps([
        {"context": "../../evil", "saved_at": 1,
         "values": {"text": "x"}},
        {"context": "", "saved_at": "ontem", "values": {"text": "x"}},
        {"context": "", "saved_at": 2,
         "values": {"text": "bom\n", "token": "planted"}},
        "junk",
    ]), encoding="utf-8")
    state = DraftState(path)
    assert state.get("").values == {"text": "bom\n"}


def test_draft_rides_the_local_backup_owner_only(shelf, tmp_path):
    _, base, path = shelf
    _, page = get_write(base)
    token = token_of(page)
    publish(base, token)
    post(base, "/write/draft", write_fields(token))
    archive = tmp_path / "shelf.zip"
    create_backup(path, archive)
    restored = tmp_path / "restored"
    restore_backup(archive, restored)
    draft = DraftState(restored).get("")
    assert draft is not None and CANARY in draft.values["text"]
    assert (restored / "drafts.json").stat().st_mode & 0o077 == 0


def test_concurrent_draft_saves_leave_a_whole_file(tmp_path):
    state = DraftState(tmp_path)
    contexts = ["cl1-" + f"{i:064x}" for i in range(8)]
    threads = [threading.Thread(
        target=state.save,
        args=({"text": f"texto {i}\n", "edition_of": c},))
        for i, c in enumerate(contexts)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    again = DraftState(tmp_path)
    assert all(again.get(c) is not None for c in contexts)


def test_draft_words_in_portuguese(tmp_path, monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    reader = Reader(Node(name="pt", path=tmp_path / "shelf"))
    reader.save_draft(write_fields(""))
    draft = reader.drafts.get("")
    page = reader.write_page(values=draft.values,
                             draft_saved_at=draft.saved_at).decode()
    for words in ("Guardar rascunho nesta máquina",
                  "Rascunho guardado nesta máquina",
                  "ainda não publicado", "Descartar rascunho",
                  "nunca sincronizado",
                  "Publicar na minha prateleira"):
        assert words in page, words
    assert "Keep a draft" not in page


# -- (6a) one comment per submission ---------------------------------

def work_page(base, work_id):
    status, _, body = request(base, "GET", f"/work/{work_id}")
    assert status == 200
    return body.decode()


def submission_of(page: str, action: str) -> str:
    form = re.search(
        rf'<form action="{re.escape(action)}"[^>]*>(.*?)</form>',
        page, flags=re.S)
    assert form, action
    match = re.search(r'name="submission_id" value="([0-9a-f]{32})"',
                      form.group(1))
    assert match, "the form carries a submission id"
    return match.group(1)


def base_own_notes_of(page: str, action: str) -> str:
    form = re.search(
        rf'<form action="{re.escape(action)}"[^>]*>(.*?)</form>',
        page, flags=re.S)
    assert form, action
    match = re.search(r'name="base_own_notes" value="([^"]*)"',
                      form.group(1))
    assert match, "the form carries its base own-notes"
    return match.group(1)


def test_double_click_signs_one_comment(shelf):
    node, base, _ = shelf
    _, page = get_write(base)
    token = token_of(page)
    publish(base, token)
    work_id = work_id_for(TEXT.encode())
    page = work_page(base, work_id)
    fields = {"token": token_of(page), "kind": "comment", "rating": "",
              "text": "Obrigado!",
              "submission_id": submission_of(page, f"/note/{work_id}")}
    for _ in range(3):  # the double click and the impatient resend
        status, _, _ = post(base, f"/note/{work_id}", fields)
        assert status == 303
    assert node.comment_count(work_id) == 1
    assert len(node.notes) == 1
    # A fresh form with the same words is a new, legitimate comment:
    # idempotence is of the submission, never of the content. The
    # fresh form is submitted whole, as a browser sends it -- since
    # 0.42.4 it also carries base_own_notes, the shelf's own notes
    # as rendered, which is how the reader tells a deliberate fresh
    # posting from a stale second tab (which is refused).
    page = work_page(base, work_id)
    fresh = dict(fields,
                 submission_id=submission_of(page, f"/note/{work_id}"),
                 base_own_notes=base_own_notes_of(page, f"/note/{work_id}"))
    assert fresh["submission_id"] != fields["submission_id"]
    post(base, f"/note/{work_id}", fresh)
    assert node.comment_count(work_id) == 2
    # The same id with edited words (back button, then fix) never
    # loses the new text.
    post(base, f"/note/{work_id}",
         dict(fields, text="Obrigado, de verdade!"))
    texts = [n.text for n in node.notes_for(work_id)]
    assert "Obrigado, de verdade!" in texts
    assert node.comment_count(work_id) == 3


def test_double_click_like_is_one_record(shelf):
    node, base, _ = shelf
    # Somebody else's article: your own offers no like button and
    # the server refuses a self-like, so the double click that
    # must sign once is a reader's.
    record = node.add_work(
        TEXT.encode(), Identity.generate(), title="Artigo de outra",
        author="Outra Autora", format="md", kind="opinion",
        license="CC BY 4.0")
    work_id = record.work_id
    page = work_page(base, work_id)
    fields = {"token": token_of(page), "liked": "1",
              "submission_id": submission_of(page, f"/like/{work_id}")}
    for _ in range(2):
        status, _, _ = post(base, f"/like/{work_id}", fields)
        assert status == 303
    assert len(node.notes) == 1 and len(node.likers_for(work_id)) == 1
    # Undoing from a fresh form still works.
    page = work_page(base, work_id)
    post(base, f"/like/{work_id}",
         {"token": token_of(page), "liked": "0",
          "submission_id": submission_of(page, f"/like/{work_id}")})
    assert len(node.likers_for(work_id)) == 0


def test_submission_id_is_scoped_and_forgery_loses_nothing():
    node = Node(name="notes")
    mine, other = Identity.generate(), Identity.generate()
    record = node.add_work(b"Um livro.\n", mine, title="Livro",
                           author="Autora", format="txt")
    work_id = record.work_id
    sid = "ab" * 16
    theirs = node.publish_note(other, work_id, "Primeiro.",
                               submission_id=sid)
    # Another key reusing the id is another signer, not a duplicate.
    ours = node.publish_note(mine, work_id, "Primeiro.",
                             submission_id=sid)
    assert ours.note_id != theirs.note_id
    assert node.publish_note(mine, work_id, "Primeiro.",
                             submission_id=sid) is ours
    # A malformed or invented id never eats the words: the server
    # mints its own nonce, exactly as before this fix.
    for bad in ("", "xyz", "AB" * 16, "../../evil", "a" * 500):
        note = node.publish_note(mine, work_id, f"nota {bad[:4]}",
                                 submission_id=bad)
        assert note.verify()
    # Same id, different work or rating: a new note, nothing lost.
    second = node.add_work(b"Outro.\n", mine, title="Outro",
                           author="Autora", format="txt")
    assert node.publish_note(mine, second.work_id, "Primeiro.",
                             submission_id=sid).work_id == second.work_id
    assert node.publish_note(mine, work_id, "Primeiro.", kind="review",
                             rating=5, submission_id=sid).rating == 5


def test_concurrent_resubmits_sign_one_note():
    node = Node(name="race")
    identity = Identity.generate()
    record = node.add_work(b"Um livro.\n", identity, title="Livro",
                           author="Autora", format="txt")
    results, errors = [], []

    def submit():
        try:
            results.append(node.publish_note(
                identity, record.work_id, "Ao mesmo tempo.",
                submission_id="cd" * 16))
        except Exception as error:  # noqa: BLE001 - asserted below
            errors.append(error)

    threads = [threading.Thread(target=submit) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not errors
    assert len({n.note_id for n in results}) == 1
    assert node.comment_count(record.work_id) == 1
