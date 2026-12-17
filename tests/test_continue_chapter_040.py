"""Continue reading lands on the saved chapter; no typed percent needed.

The card used to open the book at the top, progress could only be a
percent typed by hand at the bottom of a whole book, and every card
carried the record's long English legal paragraph. Now the reading
page offers marking the place by the book's own chapter name (no
script, percent recomputed server-side from the verified book), the
card links straight to that chapter, a typed percent still lands
approximately, and the legal text lives on the work page only.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader
from cypherlibrary.reading import ReadingEntry

from test_app_reading_027 import SOURCE_BOOK

@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


LICENSE = ("Public domain in Brazil (author died more than 70 years "
           "ago); source edition license terms in English here")


def shelf():
    node = Node(name="continue-040")
    record = node.add_work(
        SOURCE_BOOK, Identity.generate(), title="Meu Livro",
        author="Ana Autora", format="epub", license=LICENSE)
    return Reader(node), record


def test_mark_chapter_exact_and_card_lands_there():
    reader, record = shelf()
    page = reader.read_page(record.work_id).decode()
    assert "Marcar onde você parou" in page
    assert 'name="chapter"' in page and "Capítulo Três" in page
    entry = reader.mark_chapter(record.work_id, "titulo-3")
    assert entry.place == "titulo-3"
    assert entry.place_label == "Capítulo Três"
    assert entry.status == "reading" and 0 <= entry.percent < 100
    page = reader.read_page(record.work_id).decode()
    assert '<span id="continuar"></span><h' in page
    assert 'id="titulo-3"' in page.split('id="continuar"', 1)[1][:40]
    assert "Continuar de onde você parou: Capítulo Três" in page
    assert "(aproximado)" not in page
    home = reader.home().decode()
    assert f"/read/{record.work_id}?to=continuar#continuar" in home
    assert "Você parou em: Capítulo Três" in home
    assert "Continuar de onde você parou" in home


def test_mark_refuses_unknown_chapter_and_keeps_note():
    reader, record = shelf()
    reader.reading.set(record.work_id, "reading", 10, "minha nota")
    with pytest.raises(ValueError):
        reader.mark_chapter(record.work_id, "titulo-999")
    with pytest.raises(ValueError):
        reader.mark_chapter(record.work_id, '"><script>')
    entry = reader.mark_chapter(record.work_id, "titulo-2")
    assert entry.note == "minha nota"


def test_typed_percent_still_approximate_and_anchored():
    reader, record = shelf()
    reader.reading.set(record.work_id, "reading", 50, "")
    page = reader.read_page(record.work_id).decode()
    assert 'id="continuar"' in page and "(aproximado)" in page
    assert f"/read/{record.work_id}?to=continuar#continuar" in reader.home().decode()
    # Typing a percent again clears a marked chapter: one truth.
    reader.mark_chapter(record.work_id, "titulo-3")
    reader.reading.set(record.work_id, "reading", 20, "")
    assert reader.reading.get(record.work_id).place == ""


def test_legal_paragraph_off_cards_still_on_work_page():
    reader, record = shelf()
    assert LICENSE not in reader.home().decode()
    assert LICENSE in reader.work_page(record.work_id).decode()


def test_place_persistence_is_strict():
    reader, record = shelf()
    entry = reader.mark_chapter(record.work_id, "titulo-2")
    again = ReadingEntry.from_dict(entry.to_dict())
    assert again.place == "titulo-2" and again.place_label
    bad = entry.to_dict(); bad["place"] = 'x" onmouseover="y'
    assert ReadingEntry.from_dict(bad) is None
    bad = entry.to_dict(); bad["status"] = "want"; bad["percent"] = 0
    assert ReadingEntry.from_dict(bad) is None
    # Old files without the fields still load.
    old = {k: v for k, v in entry.to_dict().items()
           if k not in ("place", "place_label")}
    assert ReadingEntry.from_dict(old) is not None
