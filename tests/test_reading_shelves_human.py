"""The reading statuses are shelves a person can see and trust.

Reproduced over HTTP before the fix, in Portuguese, on a fresh
shelf: a book marked "quero ler" appeared in no section at all,
finished books had no shelf either, the opening showcase never
showed "Continuar lendo", the chapter-mark form existed only at
the top of a whole book, an emptied percent field silently erased
55% down to 0%, and 101 / abc / -5 / an unknown chapter answered a
bare plain-text 400 ("progresso inválido") with no way back.

Now want-to-read and finished are paged shelves like Continue
reading, the opening leads with the books in hand, the chapter
form is also where reading stops, a blank percent changes
nothing, and every refused save is a Portuguese page with the form
again and the way back. Everything here walks the real screens
over HTTP, except the past-the-cap paging, which builds catalog
records directly like the Continue-reading paging tests.
"""

import http.client
import re
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.reader import MAX_RESULTS, Reader
from cypherlibrary.reading import ReadingEntry, ReadingState

from test_app_reading_027 import SOURCE_BOOK


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


class Shelf:
    def __init__(self):
        self.node = Node(name="reading-shelves")
        self.identity = Identity.generate()
        self.books = {}
        self.server = self.base = None

    def add(self, title, data=None, fmt="txt"):
        record = self.node.add_work(
            data if data is not None
            else f"Texto de {title}. ".encode() * 20,
            self.identity, title=title, author="Ana Autora",
            format=fmt, license="Public domain")
        self.books[title] = record
        return record

    def start(self):
        self.server, self.base = serve_reader_in_thread(self.node)
        return self

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection(
            self.base.split("://", 1)[1], timeout=15)
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        payload = response.read().decode("utf-8", "replace")
        result = response.status, dict(response.getheaders()), payload
        conn.close()
        return result

    def token(self, work_id):
        _, _, page = self.request("GET", f"/work/{work_id}")
        return re.search(
            r'name="token" value="([0-9a-f]+)"', page).group(1)

    def progress(self, work_id, raw=None, **fields):
        fields.setdefault("token", self.token(work_id))
        body = raw if raw is not None else urllib.parse.urlencode(fields)
        if raw is not None:
            body = f"token={fields['token']}&{raw}"
        return self.request(
            "POST", f"/progress/{work_id}", body,
            {"Content-Type": "application/x-www-form-urlencoded"})


@pytest.fixture()
def shelf():
    made = Shelf()
    for title in ("Livro Quero", "Livro Lendo", "Livro Fim"):
        made.add(title)
    made.start()
    yield made
    made.server.shutdown()
    made.server.server_close()


def _marked(shelf):
    assert shelf.progress(shelf.books["Livro Quero"].work_id,
                          status="want", percent="0",
                          note="dica da Ana")[0] == 303
    assert shelf.progress(shelf.books["Livro Lendo"].work_id,
                          status="reading", percent="55",
                          note="cap 9")[0] == 303
    assert shelf.progress(shelf.books["Livro Fim"].work_id,
                          status="finished", percent="100",
                          note="")[0] == 303


def test_want_and_finished_are_visible_shelves(shelf):
    _marked(shelf)
    status, _, page = shelf.request("GET", "/shelf")
    assert status == 200
    want = page.split(">Quero ler</h2>")[1].split("<h2>")[0]
    assert "Livro Quero" in want and "dica da Ana" in want
    assert "Livro Lendo" not in want and "Livro Fim" not in want
    assert "0% lido" not in want
    # Held and readable: one click starts it.
    assert f'/read/{shelf.books["Livro Quero"].work_id}"' in want
    finished = page.split(">Terminados</h2>")[1]
    assert "Livro Fim" in finished and "terminado" in finished
    assert "Livro Quero" not in finished
    assert "<script" not in page.lower()


def test_opening_shows_continue_reading_only_when_there_is_some(shelf):
    _, _, page = shelf.request("GET", "/")
    assert "Continuar lendo" not in page
    _marked(shelf)
    _, _, page = shelf.request("GET", "/")
    assert "Continuar lendo" in page and "Livro Lendo" in page
    assert "55% lido" in page
    work_id = shelf.books["Livro Lendo"].work_id
    assert f"/read/{work_id}?to=continuar#continuar" in page
    # The book in hand comes before the showcase book.
    assert page.index("Continuar lendo") < page.index("Brás Cubas")


def test_opening_keeps_continue_reading_short_and_honest():
    made = Shelf()
    for i in range(7):
        made.add(f"Livro {i}")
    made.start()
    try:
        for i in range(7):
            assert made.progress(
                made.books[f"Livro {i}"].work_id, status="reading",
                percent=str(10 + i), note="")[0] == 303
        _, _, page = made.request("GET", "/")
        assert page.count("% lido") == 5
        assert "As 5 mais recentes de 7 obras" in page
        assert "Veja todas na sua prateleira" in page
        _, _, shelf_page = made.request("GET", "/shelf")
        assert shelf_page.count("% lido") == 7
    finally:
        made.server.shutdown()
        made.server.server_close()


def test_chapter_mark_form_also_at_the_end_and_it_works(shelf):
    epub = shelf.add("Livro Capítulos", SOURCE_BOOK, fmt="epub")
    status, _, page = shelf.request(
        "GET", f"/read/{epub.work_id}?open=1")
    assert status == 200
    assert page.count('class="chapter-mark"') == 2
    assert page.rfind('class="chapter-mark"') > page.find("</article>")
    assert page.count("Marcar onde você parou") == 2
    # The end form is a real form: its chapter saves the place.
    end_form = page.rsplit('class="chapter-mark"', 1)[1]
    anchor = re.findall(r'<option value="(titulo-\d+)"', end_form)[1]
    status, headers, _ = shelf.progress(epub.work_id, chapter=anchor)
    assert status == 303 and "#continuar" in headers["Location"]
    _, _, page = shelf.request("GET", "/shelf")
    assert "Continuar lendo" in page and "Livro Capítulos" in page


def test_blank_percent_never_erases_saved_progress(shelf):
    _marked(shelf)
    work_id = shelf.books["Livro Lendo"].work_id
    # Exactly what a browser sends for an emptied number field.
    status, headers, page = shelf.progress(
        work_id, raw="status=reading&percent=&note=cap+9")
    assert status == 400
    assert headers["Content-Type"].startswith("text/html")
    assert "a porcentagem ficou em branco" in page
    assert "continua em 55%" in page
    assert "Voltar ao livro" in page and "Salvar progresso" in page
    _, _, work = shelf.request("GET", f"/work/{work_id}")
    assert "Seu progresso: lendo, 55%" in work
    # Blank with a status change does not erase either.
    status, _, _ = shelf.progress(
        work_id, raw="status=want&percent=&note=")
    assert status == 400
    _, _, work = shelf.request("GET", f"/work/{work_id}")
    assert "55%" in work
    # Typing 0 on purpose still starts over.
    assert shelf.progress(work_id, status="want", percent="0",
                          note="")[0] == 303
    _, _, page = shelf.request("GET", "/shelf")
    want = page.split(">Quero ler</h2>")[1].split("<h2>")[0]
    assert "Livro Lendo" in want


def test_blank_percent_with_nothing_to_lose_and_finished(shelf):
    fresh = shelf.books["Livro Quero"].work_id
    assert shelf.progress(
        fresh, raw="status=want&percent=&note=depois")[0] == 303
    _, _, page = shelf.request("GET", "/shelf")
    assert "Livro Quero" in page.split(">Quero ler</h2>")[1]
    # Finished needs no percent at all, even over saved progress.
    work_id = shelf.books["Livro Lendo"].work_id
    assert shelf.progress(work_id, status="reading", percent="55",
                          note="")[0] == 303
    assert shelf.progress(
        work_id, raw="status=finished&percent=&note=")[0] == 303
    _, _, work = shelf.request("GET", f"/work/{work_id}")
    assert "Seu progresso: terminado, 100%" in work


@pytest.mark.parametrize("fields,words", [
    ({"status": "reading", "percent": "101"},
     "digite um número inteiro de 0 a 100"),
    ({"status": "reading", "percent": "abc"},
     "digite um número inteiro de 0 a 100"),
    ({"status": "reading", "percent": "-5"},
     "digite um número inteiro de 0 a 100"),
    ({"status": "reading", "percent": "5.5"},
     "digite um número inteiro de 0 a 100"),
    ({"status": "reading", "percent": "9" * 5000},
     "digite um número inteiro de 0 a 100"),
    ({"status": "voando", "percent": "10"},
     "escolha quero ler, lendo ou terminado"),
])
def test_refused_progress_is_a_portuguese_page_with_a_way_back(
        shelf, fields, words):
    _marked(shelf)
    work_id = shelf.books["Livro Lendo"].work_id
    status, headers, page = shelf.progress(
        work_id, note="minha nota nova", **fields)
    assert status == 400
    assert headers["Content-Type"].startswith("text/html")
    assert "Não deu certo:" in page and words in page
    assert "Nada foi mudado" in page
    # What was typed comes back; the saved line stays the truth.
    assert 'value="minha nota nova"' in page
    assert "Seu progresso: lendo, 55%" in page
    assert f'href="/read/{work_id}"' in page
    assert f'href="/work/{work_id}"' in page
    assert 'href="/shelf"' in page
    _, _, work = shelf.request("GET", f"/work/{work_id}")
    assert "Seu progresso: lendo, 55% — cap 9" in work


def test_unknown_chapter_is_a_human_page_too(shelf):
    epub = shelf.add("Livro Capítulos", SOURCE_BOOK, fmt="epub")
    status, headers, page = shelf.progress(
        epub.work_id, chapter="titulo-999")
    assert status == 400
    assert headers["Content-Type"].startswith("text/html")
    assert "não está no índice deste livro" in page
    assert "Voltar ao livro" in page


def test_want_and_finished_page_past_the_cap():
    total = MAX_RESULTS + 3
    node = Node()
    state = ReadingState(None)
    for i in range(total):
        work_id = "cl1-%064x" % i
        node.records[f"r{i}"] = CatalogRecord(
            work_id=work_id, title=f"Obra {i:04d}",
            author="Uma Autora", format="txt", curator="c" * 64,
            signature="b" * 128)
        state.entries[work_id] = ReadingEntry(
            work_id, "want", 0, "", updated=i)
    reader = Reader(node, reading=state)
    first = reader.home().decode()
    want = first.split(">Quero ler</h2>")[1].split("<h2>")[0]
    assert want.count('class="work work-card"') == MAX_RESULTS
    assert f"de {total} obras que você quer ler" in want
    assert "/shelf?want_page=2#want-to-read" in want
    second = reader.home(want_page=2).decode()
    want = second.split(">Quero ler</h2>")[1].split("<h2>")[0]
    assert want.count('class="work work-card"') == 3
    assert "Obra 0000" in want
    # Past the end clamps, a malformed page reports in its section.
    assert reader.home(want_page=999) == reader.home(want_page=2)
    bad = reader.home(want_error="want_page deve ser um número").decode()
    assert "Esse número de página não funciona" in bad
    assert "Obra" in bad  # the catalog still lists


def _upload(shelf, fields, filename, data):
    boundary = "----liv-license-test"
    chunks = [
        f"--{boundary}\r\nContent-Disposition: form-data; "
        f'name="{name}"\r\n\r\n{value}\r\n'.encode()
        for name, value in fields.items()]
    chunks.append(
        f"--{boundary}\r\nContent-Disposition: form-data; "
        f'name="book"; filename="{filename}"\r\n\r\n'.encode()
        + data + b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode())
    return shelf.request(
        "POST", "/add", b"".join(chunks),
        {"Content-Type":
         f"multipart/form-data; boundary={boundary}"})


def test_blank_license_signs_nothing_and_keeps_the_form(shelf):
    token = shelf.token(shelf.books["Livro Quero"].work_id)
    fields = {"token": token, "title": "Livro Novo",
              "author": "Ana Autora", "year": "1899",
              "language": "pt", "license": "   ",
              "tags": "romance"}
    data = "Um livro novo para a prateleira.".encode()
    status, headers, page = _upload(shelf, fields, "novo.txt", data)
    assert status == 400
    assert headers["Content-Type"].startswith("text/html")
    assert "não pode ficar em branco" in page
    assert "nada foi adicionado" in page
    # Everything typed is still in the form.
    for value in ("Livro Novo", "Ana Autora", "1899", "romance"):
        assert f'value="{value}"' in page
    assert not any(r.title == "Livro Novo"
                   for r in shelf.node.records.values())
    # The declaration typed, the same book enters signed with it.
    fields["license"] = "Domínio público: autora morta há mais de 70 anos"
    status, headers, _ = _upload(shelf, fields, "novo.txt", data)
    assert status == 303
    record = [r for r in shelf.node.records.values()
              if r.title == "Livro Novo"][0]
    assert record.license.startswith("Domínio público")
    # An exact duplicate signs nothing new, so it needs no new claim.
    fields["license"] = ""
    status, headers, _ = _upload(shelf, fields, "novo.txt", data)
    assert status == 303 and "already=1" in headers["Location"]
