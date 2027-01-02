"""Four small real flaws the hidden clients measured (2026-12-18).

The window refused an ancient year a person typed ("44 a.C." was
"not a whole number", -44 was outside 1-2100) and displayed a BC
record that arrived another way as "(-44)", while the terminal and
the signed record had carried -5000 to 2200 all along -- two
products.  ``HEAD`` met the stock library's raw 501, Python version
in the banner.  A zero inside the books' text was a dead end: no New
books, no catalog, no next step, though the catalog zero had been
given all three.  And Write prefilled the author with the raw
``curator-<hash>`` pseudonym, so whoever just clicked Publish was
signed onto every card as a hash.

The repairs, held here: one strict typed-year reading shared by the
window, its filters, and the terminal (a range or trailing words are
refused, never guessed; the signed integer does not change shape);
BC years read as people write them, with the exact signed value kept
under the record details; methods this window does not speak answered
405 by the window itself -- HEAD above all never runs the GET, whose
routes claim one-time consented steps and prepare books; a full-text
zero that says where to go next; and a pen name asked for once,
remembered only from works this shelf itself wrote, never from a
classic it merely catalogued.
"""

import http.client
import re

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary.cli import main
from cypherlibrary.reader import Reader, _filters_from_params

from test_stale_tab_reading_size_and_batch_author import BATCH


def portuguese(tmp_path, monkeypatch, name="pt"):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    return Reader(Node(name=name, path=tmp_path / name))


def add(reader, title, year, author="Autor Antigo", text=b"texto antigo\n"):
    return reader.add_upload(
        {"license": "Public domain", "title": title,
         "author": author, "year": year},
        f"{title}.txt", text)


# --- an ancient year, typed and displayed -------------------------------

def test_the_window_takes_44_bc_as_a_person_types_it(tmp_path,
                                                      monkeypatch):
    reader = portuguese(tmp_path, monkeypatch)
    work_id, _ = add(reader, "Comentários Antigos", "44 a.C.")
    (record,) = reader.node.records_for(work_id)
    assert record.year == -44 and record.verify()

    card = reader.search("Comentários Antigos").decode()
    assert "(44 a.C.)" in card and "(-44)" not in card
    page = reader.work_page(work_id).decode()
    assert "44 a.C." in page
    # The plain line spells the era out; the audit fold keeps the
    # exact signed integer, untouched.
    assert "Detalhes da ficha" in page and "-44" in page

    # The filters speak the same years, and what comes back into
    # the form is what a person typed, not a bare minus sign.
    filters = _filters_from_params(
        {"year_from": ["100 a.C."], "year_to": ["1 a.C."]}, "pt-BR")
    assert (filters.year_from, filters.year_to) == (-100, -1)
    found = reader.search("", filters=filters).decode()
    assert "Comentários Antigos" in found
    assert 'value="100 a.C."' in found and 'value="-100"' not in found

    # The add forms no longer bar the era in the browser itself.
    form = reader.add_page().decode()
    assert 'min="1" max="2100"' not in form
    assert "44 a.C." in form


@pytest.mark.parametrize("typed,year", [
    ("-44", -44), ("44 a.C", -44), ("44 BC", -44), ("500 BCE", -500),
    ("44 antes de Cristo", -44), ("-44 a.C.", -44),  # never flipped back
    ("1881", 1881), ("44 d.C.", 44), ("2150", 2150),  # catalog bound, not 2100
    ("5000 a.C.", -5000),
])
def test_typed_years_one_reading(tmp_path, monkeypatch, typed, year):
    reader = portuguese(tmp_path, monkeypatch, name=f"y{abs(year)}{len(typed)}")
    work_id, _ = add(reader, "Obra Datada", typed)
    assert reader.node.records_for(work_id)[0].year == year


@pytest.mark.parametrize("typed", [
    "44 livros", "400–350 a.C.", "c. 500 a.C.", "-44 d.C.", "ano 44",
    "44.5", "1e3",
])
def test_a_year_that_is_not_one_year_is_refused_never_guessed(
        tmp_path, monkeypatch, typed):
    reader = portuguese(tmp_path, monkeypatch)
    with pytest.raises(ValueError) as caught:
        add(reader, "Obra Datada", typed)
    assert "44 a.C." in str(caught.value)  # the way out, by example
    assert not reader.node.records


@pytest.mark.parametrize("typed", ["0", "5001 a.C.", "2201"])
def test_the_window_bounds_are_the_records_bounds(tmp_path, monkeypatch,
                                                  typed):
    reader = portuguese(tmp_path, monkeypatch)
    with pytest.raises(ValueError) as caught:
        add(reader, "Obra Datada", typed)
    said = str(caught.value)
    assert "não existe ano 0" in said and "5000 a.C." in said
    assert not reader.node.records


def test_the_batch_year_takes_bc_too(tmp_path, monkeypatch):
    reader = portuguese(tmp_path, monkeypatch)
    report = reader.add_many_uploads(
        dict(BATCH, author="Autor Antigo", year="384 a.C."),
        [("retorica.txt", b"a retorica\n")])
    assert report[0]["status"] == "added", report
    (record,) = reader.node.records.values()
    assert record.year == -384


def test_the_terminal_takes_the_typed_era_too(tmp_path, capsys):
    path = tmp_path / "comentarios.txt"
    path.write_text("comentarios\n", encoding="utf-8")
    assert main(["--data", str(tmp_path / "shelf"), "add", str(path),
                 "--title", "Comentários", "--author", "A",
                 "--year", "44 a.C."]) == 0
    capsys.readouterr()
    assert main(["--data", str(tmp_path / "shelf"), "search",
                 "--year-to", "1 a.C."]) == 0
    assert "(44 BC)" in capsys.readouterr().out


# --- HEAD and the other methods -----------------------------------------

@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="head-shelf", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    yield node, base
    server.shutdown()


def request(base, method, path, headers=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1], timeout=10)
    conn.request(method, path, headers=headers or {})
    response = conn.getresponse()
    result = response.status, dict(response.getheaders()), response.read()
    conn.close()
    return result


def test_head_is_answered_by_liv_never_the_stock_501(shelf):
    _, base = shelf
    for path in ("/", "/shelf", "/stocking/invented-step",
                 "/backup", "/no-such-page"):
        status, headers, body = request(base, "HEAD", path)
        # 405, not a GET without a body: reader GETs claim one-time
        # consented stocking steps and prepare books, so a probe
        # must never run one. (0.42.30: the byte doors -- a book's
        # /download and the showcase's own files -- do answer
        # HEAD, with headers only; see test_clients_04229_fixes.)
        # (0.42.50: Allow is honest per route -- off the byte doors
        # HEAD is refused, so it is no longer announced here.)
        assert status == 405, path
        assert headers["Allow"] == "GET, POST"
        assert body == b"" and headers["Content-Length"] == "0"
        assert "Python" not in headers.get("Server", "")
        assert "BaseHTTP" not in headers.get("Server", "")
    # The ordinary pages stop advertising the interpreter too.
    status, headers, _ = request(base, "GET", "/help")
    assert status == 200
    assert "Python" not in headers.get("Server", "")
    # Even a method nobody named keeps the interpreter to itself.
    _, headers, _ = request(base, "BREW", "/shelf")
    assert headers.get("Server") == "LIV"


@pytest.mark.parametrize("method", ["PUT", "DELETE", "PATCH", "OPTIONS",
                                    "TRACE"])
def test_other_methods_get_the_same_polite_refusal(shelf, method):
    node, base = shelf
    status, headers, body = request(base, method, "/shelf")
    assert status == 405 and headers["Allow"] == "GET, POST"
    assert b"Python" not in body and b"501" not in body
    assert not node.records  # nothing was changed


# --- zero inside the text -------------------------------------------------

def test_a_full_text_zero_says_where_to_go_next(tmp_path, monkeypatch):
    reader = portuguese(tmp_path, monkeypatch)
    add(reader, "Livro Guardado", "1900", text="palavras daqui\n".encode())
    page = reader.search("xyzzyqq", full_text=True).decode()
    assert "Nenhum resultado dentro das obras guardadas aqui" in page
    # The catalog with the same words, new books, and adding one's
    # own -- and the honest reason a book can be missing here.
    assert 'href="/search?q=xyzzyqq"' in page
    assert 'href="/channel"' in page and 'href="/add"' in page
    assert "só lê as obras guardadas aqui" in page
    assert "rede viva" in page

    # A quoted phrase that is nowhere offers the same words without
    # the quotes, one click away, instead of a retype.
    page = reader.search('"frase ausente aqui"', full_text=True).decode()
    assert "sem as aspas" in page
    assert "full=1" in page and "frase+ausente+aqui" in page


def test_a_full_text_zero_on_an_empty_shelf_offers_the_starter_works(
        tmp_path, monkeypatch):
    reader = portuguese(tmp_path, monkeypatch)
    page = reader.search("ressaca", full_text=True).decode()
    assert 'action="/starter-works"' in page
    assert 'href="/channel"' in page and 'href="/add"' in page


# --- the pen name ---------------------------------------------------------

WRITE = {"title": "Texto Meu", "kind": "opinion", "language": "pt",
         "license_choice": "CC BY-SA 4.0", "license_custom": "",
         "tags": "", "edition_of": "", "text": "Palavras minhas.\n"}


def author_value(page):
    match = re.search(r'name="author"[^>]*value="([^"]*)"', page)
    assert match, "the Write form carries an author field"
    return match.group(1)


def test_write_asks_a_pen_name_never_signs_the_hash(tmp_path, monkeypatch):
    reader = portuguese(tmp_path, monkeypatch)
    page = reader.write_page().decode()
    assert author_value(page) == ""
    assert "curator-" not in page
    assert "nome de pena" in page
    # Looking at the form mints no key behind the reader's back.
    assert not (tmp_path / "pt" / "curator.key").exists()

    # Blank still refuses, in the same plain words, text preserved
    # by the caller as before.
    with pytest.raises(ValueError) as caught:
        reader.publish_text(dict(WRITE, author=""))
    assert "nome de pena" in str(caught.value)

    reader.publish_text(dict(WRITE, author="Marina de Prova"))
    # Asked once: the next fresh form carries the pen name.
    assert author_value(reader.write_page().decode()) == "Marina de Prova"


def test_the_pen_name_is_never_a_catalogued_classic(tmp_path, monkeypatch):
    reader = portuguese(tmp_path, monkeypatch)
    add(reader, "Clássico Alheio", "1881", author="Autora Clássica")
    assert author_value(reader.write_page().decode()) == ""


def test_an_old_hash_byline_is_not_remembered(tmp_path, monkeypatch):
    reader = portuguese(tmp_path, monkeypatch)
    # What the old prefill signed when a person just clicked.
    reader.publish_text(
        dict(WRITE, author=reader._curator_identity().pseudonym))
    assert author_value(reader.write_page().decode()) == ""
