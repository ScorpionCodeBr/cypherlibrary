"""The place in the book is never lost in silence.

Reproduced by rigorous hidden clients on the exact 0.23.0: a
chapter marked exact (LXII, 47%) lost its chapter when only the
bookmark note was edited on the record -- the percent form arrived
prefilled and untouched, and Continue came back a chapter early,
labeled approximate, with no word that anything had been lost.
And in a long TXT read in parts, saving 55% from part 11 of 20
dropped the reader at part 1, and Continue opened part 1 too,
anchored on the progress strip: the start of the book called
where someone stopped.

Now a save that does not move the position keeps the exact
chapter and the saved part whole, the form names the marked
chapter and says what lets it go before any click, saving from
the reading page keeps the part it stood on and returns there,
and progress with no part saved (every entry from before parts
existed) walks the percent over the parts' real lengths, declared
approximate. Old reading files load with their bookmarks intact.
"""

import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlencode

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary import reader as reader_module
from cypherlibrary.reader import Reader, serve_reader_in_thread
from cypherlibrary.reading import ReadingEntry, ReadingState

from test_app_reading_027 import SOURCE_BOOK, chapter, make_book
from test_long_book_parts_0411 import _pdf


def shelf(data, fmt="txt", title="Livro Longo"):
    node = Node(name="place-1112")
    record = node.add_work(
        data, Identity.generate(), title=title, author="Ana Autora",
        format=fmt, license="Public domain")
    return Reader(node), record


def twenty_part_text():
    return "".join(f"BLOCO{n:02d} " + "palavra " * 120 + "\n\n"
                   for n in range(1, 21)).encode()


@pytest.fixture()
def small_parts(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 1000)


def part_shown(page):
    return tuple(int(n) for n in
                 re.search(r"Part (\d+) of (\d+)", page).groups())


# -- the exact chapter ------------------------------------------------

def test_editing_only_the_note_keeps_the_exact_chapter(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    reader, record = shelf(SOURCE_BOOK, fmt="epub", title="Meu Livro")
    marked = reader.mark_chapter(record.work_id, "titulo-3")
    # The form names the chapter and the rule before any click.
    work = reader.work_page(record.work_id).decode()
    assert "Você parou em: Capítulo Três" in work
    assert "Mudar só a nota do marcador mantém esse capítulo exato" \
        in work
    assert "o capítulo exato sai de propósito" in work
    # The natural gesture: same prefilled percent, a new note.
    entry = reader.save_progress(
        record.work_id, "reading", str(marked.percent),
        "reler a cena do penteado")
    assert entry.place == "titulo-3"
    assert entry.place_label == marked.place_label
    assert entry.note == "reler a cena do penteado"
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert "Continuar de onde você parou: Capítulo Três" in page
    assert "(aproximado)" not in page
    assert 'id="titulo-3"' in page.split('id="continuar"', 1)[1][:60]
    assert "Você parou em: Capítulo Três" in reader.home().decode()
    assert "Você parou em: Capítulo Três" in \
        reader.work_page(record.work_id).decode()


def test_a_percent_that_rounds_to_the_same_place_keeps_it():
    reader, record = shelf(SOURCE_BOOK, fmt="epub", title="Meu Livro")
    marked = reader.mark_chapter(record.work_id, "titulo-3")
    entry = reader.save_progress(
        record.work_id, "reading", f"{marked.percent},4", "nota")
    assert entry.percent == marked.percent
    assert entry.place == "titulo-3"


def test_a_real_move_lets_the_chapter_go_out_loud():
    reader, record = shelf(SOURCE_BOOK, fmt="epub", title="Meu Livro")
    marked = reader.mark_chapter(record.work_id, "titulo-3")
    # Said in the form first, in both languages' one rendering.
    assert "the exact chapter is let go on purpose" in \
        reader.work_page(record.work_id).decode()
    moved = (marked.percent + 20) % 90 + 5
    entry = reader.save_progress(
        record.work_id, "reading", str(moved), "")
    assert entry.place == "" and entry.place_label == ""
    assert entry.percent == moved
    # And a status change is a move too: finished keeps no place.
    reader.mark_chapter(record.work_id, "titulo-3")
    entry = reader.save_progress(record.work_id, "finished", "80", "")
    assert entry.status == "finished" and entry.percent == 100
    assert entry.place == "" and entry.part == 0


# -- the part ----------------------------------------------------------

def test_saving_from_part_eleven_continues_at_part_eleven(small_parts):
    reader, record = shelf(twenty_part_text())
    assert part_shown(reader.read_page(record.work_id).decode()) \
        == (1, 20)
    # The reading page's own form carries the part it stands on.
    page = reader.read_page(record.work_id, part=11).decode()
    assert 'name="parte" value="11"' in page
    assert 'name="partes" value="20"' in page
    entry = reader.save_progress(
        record.work_id, "reading", "55", "", part=11, part_total=20)
    assert (entry.part, entry.part_total) == (11, 20)
    continued = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert part_shown(continued) == (11, 20)
    assert "BLOCO11" in continued and "BLOCO01" not in continued
    assert "Continue from where you stopped: part 11 of 20" in continued
    assert "(approximate)" not in continued
    # The card and the record name the part too.
    assert "You stopped at part 11 of 20" in reader.home().decode()
    assert "You stopped at part 11 of 20" in \
        reader.work_page(record.work_id).decode()
    # Editing only the note, from the record or from another part,
    # never moves the saved part.
    reader.save_progress(record.work_id, "reading", "55", "nota nova")
    assert reader.reading.get(record.work_id).part == 11
    reader.save_progress(record.work_id, "reading", "55", "nota nova",
                         part=3, part_total=20)
    assert reader.reading.get(record.work_id).part == 11


def test_the_part_speaks_portuguese(small_parts, monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    reader, record = shelf(twenty_part_text())
    reader.save_progress(record.work_id, "reading", "55", "",
                         part=11, part_total=20)
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert "Continuar de onde você parou: parte 11 de 20" in page
    assert "Essa é a parte onde você estava quando salvou" in page
    assert "Você parou na parte 11 de 20" in reader.home().decode()


def test_old_progress_without_a_part_is_approximate_not_part_one(
        small_parts):
    reader, record = shelf(twenty_part_text())
    # Progress from before parts existed: a percent, nothing else.
    reader.reading.set(record.work_id, "reading", 55, "nota antiga")
    continued = reader.read_page(
        record.work_id, destination="continuar").decode()
    # 55% of twenty even parts is part 12, never the start.
    assert part_shown(continued) == (12, 20)
    assert "Continue from where you stopped (approximate): " \
        "part 12 of 20" in continued
    assert "No part was saved with this progress" in continued
    # Saving the same percent from the reading page fills the
    # exact part in, note and all.
    entry = reader.save_progress(
        record.work_id, "reading", "55", "nota antiga",
        part=11, part_total=20)
    assert entry.part == 11 and entry.note == "nota antiga"
    # A percent changed on the record keeps no stale part.
    entry = reader.save_progress(record.work_id, "reading", "80", "")
    assert entry.part == 0
    continued = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert part_shown(continued) == (17, 20)
    assert "(approximate)" in continued


def test_a_different_splitting_is_not_trusted_as_the_same_place(
        small_parts, monkeypatch):
    reader, record = shelf(twenty_part_text())
    reader.save_progress(record.work_id, "reading", "55", "",
                         part=11, part_total=20)
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 4000)
    continued = reader.read_page(
        record.work_id, destination="continuar").decode()
    shown, total = part_shown(continued)
    assert total != 20 and shown > 1
    assert "(approximate)" in continued
    assert "That is the part you were on" not in continued


def test_a_long_pdf_and_a_chapterless_epub_keep_their_part(
        monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 2000)
    pages = [f"Pagina {n} " + "palavras da pagina " * 30
             for n in range(1, 21)]
    reader, record = shelf(_pdf(pages), fmt="pdf", title="PDF Longo")
    total = part_shown(reader.read_page(record.work_id).decode())[1]
    assert total > 3
    reader.save_progress(record.work_id, "reading", "70", "",
                         part=total - 1, part_total=total)
    continued = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert part_shown(continued) == (total - 1, total)

    body = "".join(
        f"<p>BLOCO{n:02d} " + "palavra longa da historia " * 40 + "</p>"
        for n in range(1, 21))
    data = make_book([("c1", "livro.xhtml", chapter("Livro", body))])
    reader, record = shelf(data, fmt="epub", title="Sem Capitulos")
    total = part_shown(reader.read_page(record.work_id).decode())[1]
    assert total > 3
    reader.save_progress(record.work_id, "reading", "55", "",
                         part=total - 2, part_total=total)
    continued = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert part_shown(continued) == (total - 2, total)
    assert "part %d of %d" % (total - 2, total) in continued
    # No part saved: the percent's part, declared approximate.
    reader.reading.set(record.work_id, "reading", 55, "")
    continued = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert part_shown(continued)[0] > 1
    assert "(approximate)" in continued


def test_marking_a_chapter_after_a_part_keeps_one_truth(small_parts):
    reader, record = shelf(SOURCE_BOOK, fmt="epub", title="Meu Livro")
    reader.reading.set(record.work_id, "reading", 55, "nota",
                       part=2, part_total=3)
    entry = reader.mark_chapter(record.work_id, "titulo-3")
    assert entry.place == "titulo-3" and entry.part == 0
    assert entry.note == "nota"


# -- the file ------------------------------------------------------------

def test_old_reading_files_load_and_new_ones_round_trip(tmp_path):
    work = "cl1-" + "a" * 64
    old = [{"work_id": work, "status": "reading", "percent": 47,
            "note": "marcador antigo", "updated": 1_700_000_000,
            "place": "titulo-62", "place_label": "LXII — Uma ponta"},
           {"work_id": "cl1-" + "b" * 64, "status": "want", "percent": 0,
            "note": "", "updated": 1_700_000_000}]
    (tmp_path / "reading.json").write_text(json.dumps(old))
    state = ReadingState(tmp_path)
    entry = state.get(work)
    assert entry.place == "titulo-62"
    assert entry.note == "marcador antigo" and entry.part == 0
    assert state.get("cl1-" + "b" * 64).status == "want"
    saved = state.set(work, "reading", 55, "marcador antigo",
                      part=11, part_total=20)
    again = ReadingState(tmp_path).get(work)
    assert (again.part, again.part_total) == (11, 20)
    assert again.note == "marcador antigo"
    # A book in one part writes no part fields at all.
    plain = state.set("cl1-" + "b" * 64, "reading", 10, "")
    assert "part" not in plain.to_dict()
    assert ReadingEntry.from_dict(saved.to_dict()).part == 11


def test_a_hostile_part_never_loads():
    base = {"work_id": "cl1-" + "a" * 64, "status": "reading", "percent": 55,
            "note": "", "updated": 1_700_000_000,
            "part": 11, "part_total": 20}
    assert ReadingEntry.from_dict(base) is not None
    for broken in ({"part": 21}, {"part": 0}, {"part_total": 0},
                   {"part": True}, {"part": "11"}, {"part": -1},
                   {"part_total": 100_001},
                   {"status": "finished", "percent": 100},
                   {"status": "want", "percent": 0}):
        assert ReadingEntry.from_dict({**base, **broken}) is None, broken
    state = ReadingState()
    with pytest.raises(ValueError):
        state.set("cl1-" + "a" * 64, "reading", 55, "", part=21, part_total=20)


# -- over real HTTP --------------------------------------------------------

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def test_saving_over_http_returns_to_the_same_part(small_parts):
    node = Node(name="place-1112-http")
    record = node.add_work(
        twenty_part_text(), Identity.generate(), title="Livro Longo",
        author="Ana Autora", format="txt", license="Public domain")
    server, url = serve_reader_in_thread(node)
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        page = urllib.request.urlopen(
            f"{url}/read/{record.work_id}?parte=11").read().decode()
        token = re.search(r'name="token" value="([^"]+)"', page).group(1)
        form = {"token": token, "return_to": "read", "status": "reading",
                "percent": "55", "note": "", "parte": "11",
                "partes": "20"}
        request = urllib.request.Request(
            f"{url}/progress/{record.work_id}",
            data=urlencode(form).encode(), method="POST")
        with pytest.raises(urllib.error.HTTPError) as answer:
            opener.open(request)
        assert answer.value.code == 303
        assert answer.value.headers["Location"] == \
            f"/read/{record.work_id}?parte=11"
        continued = urllib.request.urlopen(
            f"{url}/read/{record.work_id}?to=continuar").read().decode()
        assert part_shown(continued) == (11, 20)
        assert "BLOCO11" in continued
        # A tampered hidden field neither blocks nor stores a place.
        form.update(percent="60", parte="999", partes="20")
        request = urllib.request.Request(
            f"{url}/progress/{record.work_id}",
            data=urlencode(form).encode(), method="POST")
        with pytest.raises(urllib.error.HTTPError) as answer:
            opener.open(request)
        assert answer.value.code == 303
        assert "parte=" not in answer.value.headers["Location"]
        continued = urllib.request.urlopen(
            f"{url}/read/{record.work_id}?to=continuar").read().decode()
        assert "(approximate)" in continued
        assert part_shown(continued)[0] > 1
    finally:
        server.shutdown()
        server.server_close()
