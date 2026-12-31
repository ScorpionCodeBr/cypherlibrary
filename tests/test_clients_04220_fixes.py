"""Hidden-client fixes on 0.42.20: resuming by the obvious button.

F1 (hurried, medium-high; common, medium-low): "Read here" on the
shelf, the record page and the search results always opened part 1,
even with progress saved; only the home page's Continue block
resumed. The work card now carries Continue itself when the book
is mid-reading.

F2 (hurried, medium): the progress form on the reading page opened
with percent 0 for a book saved from part 7 of 29, and saving it
recorded "reading, 0%" while the home page said "part 7 of 29".
When the saved entry stands on this very part with no percent, the
form now opens with the percent the part itself implies.

F3 (hurried, medium-low): the chapter selector opened on the first
chapter, so one hurried "Save this place" recorded chapter 1. The
selector now opens on the last chapter that starts in or before
the part being read (or on the saved place, as before).
"""

import re

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader, _record_line

from test_long_book_parts_0411 import long_text, shelf, total_parts


def test_card_resumes_a_book_mid_reading():
    reader, record = shelf(long_text().encode())
    reader.reading.set(record.work_id, "reading", 0, part=3,
                       part_total=9)
    card = _record_line(reader.node, record, "en",
                        reading_entry=reader.reading.get(record.work_id))
    assert "Continue where you stopped" in card
    assert "?to=continuar#continuar" in card
    assert ">Read here<" not in card


def test_card_without_progress_still_reads_from_the_start():
    reader, record = shelf(long_text().encode())
    card = _record_line(reader.node, record, "en",
                        reading_entry=reader.reading.get(record.work_id))
    assert ">Read here<" in card
    assert "to=continuar" not in card
    # A finished book is not mid-reading either.
    reader.reading.set(record.work_id, "finished", 100)
    card = _record_line(reader.node, record, "en",
                        reading_entry=reader.reading.get(record.work_id))
    assert ">Read here<" in card


def test_search_results_card_resumes():
    reader, record = shelf(long_text().encode())
    reader.reading.set(record.work_id, "reading", 40)
    page = reader.search("Livro Longo").decode()
    assert "Continue where you stopped" in page
    assert "?to=continuar#continuar" in page


def test_continue_lands_on_the_saved_part():
    reader, record = shelf(long_text().encode())
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first)
    reader.reading.set(record.work_id, "reading", 0, part=3,
                       part_total=total)
    page = reader.read_page(record.work_id,
                            destination="continuar").decode()
    assert f"Part 3 of {total}" in page


def test_progress_form_on_saved_part_implies_its_percent():
    reader, record = shelf(long_text().encode())
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first)
    part = 3
    reader.reading.set(record.work_id, "reading", 0, part=part,
                       part_total=total)
    form = reader._progress_form(record.work_id, return_to="read",
                                 part=part, part_total=total)
    implied = round((part - 1) * 100 / total)
    assert implied > 0
    assert f'name="percent" size="6" maxlength="10" value="{implied}"' in form
    # Saving what the form shows stores a percent that agrees
    # with the part, not a contradictory 0%.
    reader.save_progress(record.work_id, "reading", str(implied), "",
                         part=part, part_total=total)
    entry = reader.reading.get(record.work_id)
    assert entry.percent == implied and entry.part == part


def test_progress_form_elsewhere_keeps_saved_zero():
    reader, record = shelf(long_text().encode())
    reader.reading.set(record.work_id, "reading", 0, part=3,
                       part_total=9)
    # The record page's form (no part stands under it) is untouched.
    form = reader._progress_form(record.work_id)
    assert 'name="percent" size="6" maxlength="10" value="0"' in form


def test_chapter_selector_opens_on_the_current_chapter():
    # An EPUB with three chapters: reading the part that carries
    # the second chapter, with progress saved by percent only,
    # the selector must open on that chapter, not the first.
    from test_app_reading_027 import SOURCE_BOOK
    node = Node(name="selector-04220")
    record = node.add_work(SOURCE_BOOK, Identity.generate(),
                           title="Meu Livro", author="Ana Autora",
                           format="epub", license="Public domain")
    reader = Reader(node)
    page = reader.read_page(record.work_id).decode()
    options = re.findall(r'<option value="([^"]+)"( selected)?>', page)
    assert options, "no chapter selector on the reading page"
    # No progress saved at all: the first chapter is the honest
    # opening choice (nothing claims a place nobody saved).
    reader.reading.set(record.work_id, "reading", 60)
    page = reader.read_page(record.work_id).decode()
    selected = [value for value, mark in
                re.findall(r'<option value="([^"]+)"( selected)?>', page)
                if mark]
    assert selected, "selector opens with nothing chosen"
    assert selected[0] != options[0][0], (
        "selector still opens on the first chapter at 60%")
