"""A stale tab never eats newer words, the reading size reaches the
book, and a batch knows whose files these are.

Hidden-client findings (2026-12-18): an old Write tab silently
overwrote a newer draft (eight concurrent saves all answered 200),
"extra large" and "sans-serif" never reached the book article while
the display sample promised they did, a TXT/MD batch signed every
file as author unknown with no author/year field, and a batch error
(above all the 51st file) threw away every typed field and answered
at the top of the page.  These tests hold the repairs, the CSS one
by resolving the served cascade rather than echoing strings.
"""

import http.client
import io
import re
import threading
import zipfile
from urllib.parse import urlencode

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary.drafts import DraftState
from cypherlibrary.reader import Reader


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="stale-shelf", path=tmp_path / "shelf")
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
    match = re.search(
        rf'name="{name}" value="([^"]*)"', page)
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
    """Keep one draft and reopen it; (token, draft_id, stamp, page)."""
    token = hidden(get(base, "/write"), "token")
    assert post(base, "/write/draft", fields(token))[0] == 303
    page = get(base, "/write")
    return (token, hidden(page, "draft_id"),
            hidden(page, "draft_stamp"), page)


# --- the stale tab ---------------------------------------------------

def test_stale_tab_cannot_overwrite_a_newer_draft(shelf):
    _, base, path = shelf
    token, draft_id, stamp, _ = open_draft(base)
    assert stamp, "the form names the version it was opened from"
    # Tab A keeps a newer version from the same opened form.
    assert post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp=stamp,
        text="VERSAO-NOVA-DA-ABA-A\n"))[0] == 303
    # Tab B, still holding the old form, must not win in silence.
    status, _, body = post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp=stamp,
        text="VERSAO-VELHA-DA-ABA-B\n"))
    page = body.decode()
    assert status == 409
    assert [d.values["text"] for d in DraftState(path).all()] == [
        "VERSAO-NOVA-DA-ABA-A\n"]
    # Nothing is lost on either side: the submitted words come back
    # whole in the form, the newer draft is named and one click away,
    # and keeping both is an explicit button, not a guess.
    assert "VERSAO-VELHA-DA-ABA-B" in page
    assert f"/write?draft={draft_id}" in page
    assert "newer version" in page
    assert "Keep as a new draft" in page
    assert post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp=stamp,
        draft_mode="new",
        text="VERSAO-VELHA-DA-ABA-B\n"))[0] == 303
    assert {d.values["text"] for d in DraftState(path).all()} == {
        "VERSAO-NOVA-DA-ABA-A\n", "VERSAO-VELHA-DA-ABA-B\n"}


def test_eight_concurrent_saves_one_wins_seven_are_told(shelf):
    _, base, path = shelf
    token, draft_id, stamp, _ = open_draft(base)
    answers = []

    def save(number):
        answers.append(post(base, "/write/draft", fields(
            token, draft_id=draft_id, draft_stamp=stamp,
            text=f"CONCORRENTE-{number}\n"))[0])

    threads = [threading.Thread(target=save, args=(n,))
               for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(answers) == [303] + [409] * 7
    assert len(DraftState(path).all()) == 1


def test_missing_stamp_and_identical_resave(shelf):
    _, base, path = shelf
    token, draft_id, stamp, _ = open_draft(base)
    # A form with no stamp at all (crafted, or from before stamps)
    # does not get a free overwrite either.
    status, _, _ = post(base, "/write/draft", fields(
        token, draft_id=draft_id, text="SEM-CARIMBO\n"))
    assert status == 409
    assert DraftState(path).all()[0].values["text"] == "VERSAO-ORIGINAL\n"
    # Re-sending exactly what is already kept is a refresh, not a
    # conflict and not a duplicate.
    assert post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp="velho"))[0] == 303
    assert len(DraftState(path).all()) == 1


def test_stale_preview_publish_and_discard_lose_nothing(shelf):
    node, base, path = shelf
    token, draft_id, stamp, _ = open_draft(base)
    assert post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp=stamp,
        text="VERSAO-NOVA\n"))[0] == 303
    # Preview is a checkpoint, so a stale preview conflicts too.
    status, _, body = post(base, "/write/preview", fields(
        token, draft_id=draft_id, draft_stamp=stamp,
        text="PREVIA-VELHA\n"))
    assert status == 409 and "PREVIA-VELHA" in body.decode()
    # Publishing the stale words would sign the old text and clear
    # the newer draft; it is refused with both sides intact.
    status, _, body = post(base, "/write", fields(
        token, draft_id=draft_id, draft_stamp=stamp,
        text="PUBLICACAO-VELHA\n"))
    assert status == 409 and "PUBLICACAO-VELHA" in body.decode()
    assert not node.records
    assert DraftState(path).all()[0].values["text"] == "VERSAO-NOVA\n"
    # Even the first discard click from the stale tab is warned
    # that what it is about to judge is not what it saw.
    status, _, body = post(base, "/write/draft-discard", {
        "token": token, "edition_of": "", "draft_id": draft_id,
        "draft_stamp": stamp})
    assert status == 200 and "changed after" in body.decode()
    # The discard confirmation names the version it showed; if the
    # draft changed after that, confirming discards nothing and asks
    # again over what is really there.
    page = get(base, f"/write?draft={draft_id}")
    current = hidden(page, "draft_stamp")
    status, _, body = post(base, "/write/draft-discard", {
        "token": token, "edition_of": "", "draft_id": draft_id,
        "draft_stamp": current})
    confirmation = body.decode()
    assert status == 200 and "VERSAO-NOVA" in confirmation
    shown = hidden(confirmation, "draft_stamp")
    assert post(base, "/write/draft", fields(
        token, draft_id=draft_id, draft_stamp=current,
        text="MUDOU-DEPOIS\n"))[0] == 303
    status, _, body = post(base, "/write/draft-discard", {
        "token": token, "edition_of": "", "draft_id": draft_id,
        "draft_stamp": shown, "confirm": "1"})
    assert status == 409
    assert "MUDOU-DEPOIS" in body.decode()
    assert DraftState(path).all()[0].values["text"] == "MUDOU-DEPOIS\n"
    # Confirming over the version actually shown still discards.
    status, _, _ = post(base, "/write/draft-discard", {
        "token": token, "edition_of": "", "draft_id": draft_id,
        "draft_stamp": hidden(body.decode(), "draft_stamp"),
        "confirm": "1"})
    assert status == 303 and not DraftState(path).all()


def test_unknown_draft_is_said_plainly_and_refresh_makes_no_twin(shelf):
    _, base, path = shelf
    page = get(base, "/write?draft=" + "ab" * 16)
    assert "not on this machine" in page
    token = hidden(page, "token")
    # A forged/unknown identity creates nothing in silence; the
    # words come back with the dead identity cleared, so the next
    # click is the new draft the person can see they are making.
    status, _, body = post(base, "/write/draft", fields(
        token, draft_id="ab" * 16, text="PALAVRAS-MINHAS\n"))
    page = body.decode()
    assert status == 400
    assert "not on this machine" in page
    assert "PALAVRAS-MINHAS" in page
    assert hidden(page, "draft_id") == ""
    assert not DraftState(path).all()
    # Refresh/re-POST of a brand-new draft is the same draft.
    assert post(base, "/write/draft", fields(token))[0] == 303
    assert post(base, "/write/draft", fields(token))[0] == 303
    assert len(DraftState(path).all()) == 1
    # An explicit "keep as a new draft" of the exact same form is
    # that draft again, not a twin: it is the rescue button, and a
    # double click on it under stress must not duplicate (its own
    # tests).  A different text is still the person's call.
    page = get(base, "/write")
    status, headers, _ = post(base, "/write/draft", fields(
        token, draft_id=hidden(page, "draft_id"),
        draft_stamp=hidden(page, "draft_stamp"),
        draft_mode="new"))
    assert status == 303
    assert headers["Location"] == \
        f"/write?draft={hidden(page, 'draft_id')}"
    assert len(DraftState(path).all()) == 1
    assert post(base, "/write/draft", fields(
        token, draft_id=hidden(page, "draft_id"),
        draft_stamp=hidden(page, "draft_stamp"), draft_mode="new",
        text="OUTRO-TEXTO\n"))[0] == 303
    assert len(DraftState(path).all()) == 2


def test_403_gives_the_metadata_back_too(shelf):
    _, base, _ = shelf
    get(base, "/write")
    status, _, body = post(base, "/write", fields(
        "0" * 32, title="Artigo longo", kind="legal",
        author="Nome Assinado", language="pt",
        license_custom="Licenca Propria Marcadora",
        tags="direito, prova", text="O texto inteiro.\n"))
    page = body.decode()
    assert status == 403
    for marker in ("Artigo longo", "O texto inteiro.", "Legal article",
                   "Nome Assinado", "Licenca Propria Marcadora",
                   "direito, prova", "pt"):
        assert marker in page, marker


def test_percent_as_a_brazilian_types_it(tmp_path):
    node = Node(name="percent", path=tmp_path / "shelf")
    reader = Reader(node)
    work = "cl1-" + "0" * 64
    assert reader.save_progress(
        work, "reading", "42,5", "").percent == 43
    assert reader.save_progress(
        work, "reading", "42%", "").percent == 42
    assert reader.save_progress(
        work, "reading", " 42,4 % ", "").percent == 42
    assert reader.save_progress(
        work, "reading", "99.6", "").percent == 100
    for bad in ("150", "abc", "100,5", "-1", "4,2,5", "%"):
        with pytest.raises(ValueError):
            reader.save_progress(work, "reading", bad, "")
    # The field itself must let those spellings be typed.
    assert 'type="number" name="percent"' not in \
        reader._progress_form(work)


# --- the served cascade, resolved ------------------------------------

def served_css(reader):
    page = reader.display_page().decode()
    css = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    return page, css.split("@media")[0]  # the screen cascade


def rules(css):
    out = []
    for order, (selectors, body) in enumerate(
            re.findall(r"([^{}]+)\{([^{}]*)\}", css)):
        declarations = {}
        for piece in body.split(";"):
            if ":" in piece:
                name, value = piece.split(":", 1)
                declarations[name.strip()] = value.strip()
        for selector in selectors.split(","):
            out.append((order, " ".join(selector.split()), declarations))
    return out


def computed(css, body_classes, element):
    """The winning declarations for body/article/pre, by the real
    rules: selector match, then specificity, then order.  Only the
    simple selectors that can style these elements wholesale are
    judged; a rule this cannot parse simply does not count, which
    is why the assertions below are about sizes, not strings."""
    winners = {}
    for order, selector, declarations in rules(css):
        parts = selector.split(" ")
        if element == "body":
            if len(parts) != 1:
                continue
            head, target = parts[0], None
        else:
            if len(parts) == 1:
                head, target = None, parts[0]
            elif len(parts) == 2:
                head, target = parts
            else:
                continue
            if target != element:
                continue
        classes = []
        if head is not None:
            bits = head.split(".")
            if bits[0] != "body" or not set(bits[1:]) <= body_classes:
                continue
            classes = bits[1:]
        specificity = (len(classes),
                       (1 if head else 0) + (1 if target else 0))
        for name, value in declarations.items():
            key = (specificity, order)
            if name not in winners or key >= winners[name][0]:
                winners[name] = (key, value)
    return {name: value for name, (_, value) in winners.items()}


def pixels(value, parent):
    if value.endswith("rem"):
        return float(value[:-3]) * 16
    if value.endswith("em"):
        return float(value[:-2]) * parent
    if value.endswith("px"):
        return float(value[:-2])
    raise AssertionError(f"unjudged size {value!r}")


def reading_sizes(css, size, typeface="serif"):
    classes = {f"text-{size}", f"font-{typeface}"}
    body = computed(css, classes, "body")
    body_px = pixels(body["font-size"], 16) if "font-size" in body else 16
    article = computed(css, classes, "article")
    article_px = pixels(article["font-size"], body_px)
    pre = computed(css, classes, "pre")
    return body_px, article_px, pixels(pre["font-size"], article_px), \
        article, pre


def test_text_size_and_typeface_reach_the_book(tmp_path):
    reader = Reader(Node(name="css", path=tmp_path / "shelf"))
    page, css = served_css(reader)
    sizes = {name: reading_sizes(css, name)
             for name in ("small", "default", "large", "extra-large")}
    articles = [sizes[name][1] for name in
                ("small", "default", "large", "extra-large")]
    pres = [sizes[name][2] for name in
            ("small", "default", "large", "extra-large")]
    # The book itself grows at every step, plain text inside it too,
    # and extra large is the 1.35 the body promises -- not a sample
    # that grows while the book stays at one size.
    assert articles == sorted(articles) and len(set(articles)) == 4
    assert pres == sorted(pres) and len(set(pres)) == 4
    assert sizes["extra-large"][1] / sizes["default"][1] == \
        pytest.approx(1.35)
    assert sizes["extra-large"][2] / sizes["default"][2] == \
        pytest.approx(1.35)
    # Sans-serif reaches the article and its plain text; serif stays
    # the book face.
    _, _, _, article, pre = reading_sizes(css, "extra-large", "sans")
    assert "sans-serif" in article["font-family"]
    assert "Georgia" not in article["font-family"]
    assert "sans-serif" in pre["font-family"]
    assert "Georgia" in sizes["default"][3]["font-family"]
    # The sample sits inside a real article, so it cannot lie again.
    sample = re.search(r"<article[^>]*>(.*?)</article>", page, re.S)
    assert sample and sample.group(1).count('<p class="sample">') == 2


def test_long_words_focus_and_fields_on_a_narrow_screen(tmp_path):
    reader = Reader(Node(name="css2", path=tmp_path / "shelf"))
    _, css = served_css(reader)
    body = computed(css, set(), "body")
    assert body.get("overflow-wrap") in ("break-word", "anywhere")
    field_rules = [d for _, s, d in rules(css)
                   if s in ("input", "select", "textarea")]
    assert any(d.get("max-width") == "100%"
               and d.get("box-sizing") == "border-box"
               for d in field_rules)
    # Keyboard focus in the masthead: the outline colour, resolved
    # through the body's own variables, against the masthead --
    # WCAG asks 3:1 for the indicator.
    focus = [d for _, s, d in rules(css)
             if "masthead" in s and "focus-visible" in s]
    assert focus, "the masthead needs its own focus colour"
    colour = focus[-1].get("outline-color") or \
        focus[-1]["outline"].rsplit(" ", 1)[-1]
    var = re.fullmatch(r"var\((--[\w-]+)\)", colour)
    if var:
        colour = body[var.group(1)]

    def luminance(hex_colour):
        channels = [int(hex_colour[i:i + 2], 16) / 255
                    for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
                  for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    light, dark = sorted((luminance(colour), luminance(body["--mast"])),
                         reverse=True)
    assert (light + 0.05) / (dark + 0.05) >= 3


# --- the batch ---------------------------------------------------------

BATCH = {"license": "Public domain", "confirm_shared_license": "1",
         "language": "", "tags": "", "kind": ""}


def make_epub(title="Dom Casmurro", creator="Machado de Assis",
              date=""):
    author = f"<dc:creator>{creator}</dc:creator>" if creator else ""
    dated = f"<dc:date>{date}</dc:date>" if date else ""
    opf = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{title}</dc:title>{author}{dated}"
        "<dc:language>pt-BR</dc:language>"
        "</metadata><manifest/><spine/></package>")
    container = (
        '<?xml version="1.0"?>'
        '<container version="1.0" '
        'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" '
        'media-type="application/oebps-package+xml"/></rootfiles>'
        "</container>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr("META-INF/container.xml", container)
        archive.writestr("OEBPS/content.opf", opf)
    return buffer.getvalue()


def test_batch_author_and_year_with_honest_precedence():
    node = Node("shelf")
    reader = Reader(node)
    report = reader.add_many_uploads(
        dict(BATCH, author="Autora do Lote", year="2020",
             kind="legal"),
        [("meu-artigo.txt", "Um artigo meu.\n".encode()),
         ("outro.md", "# Outro\n".encode()),
         ("dom.epub", make_epub(date="1899")),
         ("sem-autor.epub", make_epub("Sem Autor Declarado", ""))])
    assert [row["status"] for row in report] == ["added"] * 4
    records = {r.title: r for r in node.records.values()}
    # TXT/MD state nothing, so the typed author/year are theirs.
    for title in ("meu artigo", "outro"):
        assert records[title].author == "Autora do Lote"
        assert records[title].year == 2020
        assert records[title].kind == "legal"
    # What an EPUB declares wins; the batch only fills a blank.
    assert records["Dom Casmurro"].author == "Machado de Assis"
    assert records["Dom Casmurro"].year == 1899  # declared, kept
    assert records["Sem Autor Declarado"].author == "Autora do Lote"
    assert records["Sem Autor Declarado"].year == 2020  # blank, filled
    by_name = {row["filename"]: row for row in report}
    assert "did not replace" in by_name["dom.epub"]["reason"]
    assert "batch author" in by_name["sem-autor.epub"]["reason"]
    page = reader.batch_report_page(report).decode()
    assert "without an author" not in page


def test_batch_report_counts_who_entered_without_an_author():
    node = Node("shelf")
    reader = Reader(node)
    report = reader.add_many_uploads(dict(BATCH), [
        ("um.txt", b"um\n"), ("dois.txt", b"dois\n"),
        ("dom.epub", make_epub())])
    page = reader.batch_report_page(report).decode()
    assert "2" in page and "without an author" in page
    # The form offers the field and states the precedence plainly.
    form = reader.add_page().decode()
    assert "Author of all these files (optional)" in form
    assert "never replaces" in form


def test_batch_shared_fields_refuse_once_at_the_form():
    node = Node("shelf")
    reader = Reader(node)
    files = [("a.txt", b"um\n"), ("b.txt", b"dois\n")]
    for fields in (
            dict(BATCH, license="x" * 5000),
            dict(BATCH, author="x" * 5000),
            dict(BATCH, tags=", ".join(f"t{n}" for n in range(500))),
            dict(BATCH, tags="x" * 500),
            dict(BATCH, year="mil oitocentos"),
            dict(BATCH, year="2201")):
        with pytest.raises(ValueError):
            reader.add_many_uploads(fields, files)
    assert not node.records  # refused whole, before anything signed


def multipart(fields, files):
    boundary = "livtestboundary"
    chunks = []
    for name, filename, data in files:
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; "
            f'name="{name}"; filename="{filename}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n".encode()
            + data + b"\r\n")
    for name, value in fields.items():
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; "
            f'name="{name}"\r\n\r\n{value}\r\n'.encode())
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def test_51st_file_keeps_every_typed_field(shelf):
    node, base, _ = shelf
    token = hidden(get(base, "/add"), "token")
    body, kind = multipart(
        {"token": token, "batch": "1", "kind": "legal",
         "author": "Autora Marcadora", "year": "1899",
         "license": "Licenca Marcadora", "language": "pt",
         "tags": "etiqueta-marcadora", "confirm_shared_license": "1"},
        [("books", f"livro-{n}.txt", f"texto {n}\n".encode())
         for n in range(73)])  # a whole folder
    status, _, raw = request(
        base, "POST", "/add", body=body, headers={"Content-Type": kind})
    page = raw.decode()
    assert status == 400 and not node.records
    batch = page[page.index('id="batch"'):]
    for marker in ("Autora Marcadora", "1899", "Licenca Marcadora",
                   "etiqueta-marcadora", 'value="pt"',
                   'value="legal" selected'):
        assert marker in batch, marker
    # The error sits with the batch form, says the selection itself
    # is gone and how many to pick again, and the rights box must be
    # ticked again -- the next selection is a different selection.
    assert "at most 50" in batch
    assert "does not keep your selection" in batch
    assert "tick the rights box again" in batch
    assert 'name="confirm_shared_license" value="1" required>' in batch
    assert "autofocus" in batch


def test_batch_words_in_portuguese(tmp_path, monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    node = Node(name="pt", path=tmp_path / "shelf")
    reader = Reader(node)
    form = reader.add_page().decode()
    assert "Autor de todos estes arquivos (opcional)" in form
    assert "nunca substitui" in form
    # A shared field too long refuses once, in Portuguese -- never
    # the core's English repeated file by file.
    with pytest.raises(ValueError) as caught:
        reader.add_many_uploads(
            dict(BATCH, license="x" * 5000), [("a.txt", b"um\n")])
    assert "nada foi adicionado" in str(caught.value)
    # And a file whose own metadata fails validation is refused in
    # Portuguese too.
    report = reader.add_many_uploads(dict(BATCH), [
        ("grande.epub", make_epub("T" * 3000)),
        ("um.txt", b"um\n")])
    reasons = " ".join(row["reason"] for row in report)
    assert "the catalog fields failed" not in reasons
    page = reader.batch_report_page(report).decode()
    assert "sem autor" in page


def test_conflict_words_in_portuguese(tmp_path, monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    reader = Reader(Node(name="pt2", path=tmp_path / "shelf"))
    draft = reader.save_draft(fields("", text="NOVA\n"))
    from cypherlibrary.drafts import DraftConflict
    with pytest.raises(DraftConflict) as caught:
        reader.save_draft(fields(
            "", draft_id=draft.draft_id, draft_stamp="velho",
            text="VELHA\n"))
    assert "versão mais nova" in str(caught.value)
    page = reader.write_page(
        error=str(caught.value),
        values=fields("", draft_id=draft.draft_id,
                      draft_stamp="velho", text="VELHA\n"),
        conflict=caught.value.draft).decode()
    assert "Guardar como rascunho novo" in page
    assert "versão mais nova" in page
    assert "VELHA" in page
