"""Hidden-client fixes on 0.42.21: the first save, a selector
that follows the reading, and a PDF note that tells the truth.

F1 (hurried, medium): with no save at all yet, the progress form
on a reading part opened at "want to read, 0%", and one click as
rendered recorded exactly that from part 7. The 0.42.21 fix only
implied a percent once a percent-less save already existed. A
form standing on a reading part now opens with the status and
the percent that part implies, first save included.

F2 (hurried, medium-low): after a first place was saved, the
chapter selector stuck on that old chapter while the person read
on (parts 9/20/27 still preselected it). The selector now follows
the part being read; the saved place only opens it when no
chapter starts in or before this part.

F3 (technical, medium, inherited): a PDF whose paintings this
reader cannot serve read with a note promising the images "shown
where the page paints them" and not one picture on the page. The
extractor now counts the unshown paintings and the note names
the omission instead of promising them.
"""

import re

from cypherlibrary import Identity, Node, extract_pdf_text
from cypherlibrary.reader import Reader

from test_long_book_parts_0411 import long_text, shelf, total_parts
from test_pdf_images import book, image_obj


def test_first_save_form_on_a_part_implies_reading_and_percent():
    reader, record = shelf(long_text().encode())
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first)
    part = 3
    form = reader._progress_form(record.work_id, return_to="read",
                                 part=part, part_total=total)
    implied = round((part - 1) * 100 / total)
    assert implied > 0
    assert f'value="{implied}"' in form
    assert '<option value="reading" selected>' in form
    # The base still says nothing was saved when the page opened,
    # so the stale-form protection keeps its teeth.
    assert 'name="base_status" value="none"' in form
    # Saving what the form shows records a coherent first save.
    reader.save_progress(record.work_id, "reading", str(implied), "",
                         part=part, part_total=total,
                         base=("none", 0, ""))
    entry = reader.reading.get(record.work_id)
    assert entry.status == "reading"
    assert entry.percent == implied and entry.part == part


def test_first_save_form_off_the_reading_page_is_untouched():
    reader, record = shelf(long_text().encode())
    form = reader._progress_form(record.work_id)
    assert '<option value="want" selected>' in form
    assert 'name="percent" size="6" maxlength="10" value="0"' in form


def test_preselect_follows_the_part_being_read():
    entries = [("titulo-1", "I", 0), ("titulo-2", "II", 100),
               ("titulo-3", "III", 200)]
    anchors = {"titulo-1": 1, "titulo-2": 5, "titulo-3": 9}
    chosen = Reader._preselect_anchor(
        entries, anchors, 9, fallback="titulo-1")
    assert chosen == "titulo-3"
    # Before every chapter, the saved place is the honest opener.
    chosen = Reader._preselect_anchor(
        entries, anchors, 0, fallback="titulo-2")
    assert chosen == "titulo-2"


def test_chapter_form_preselect_beats_the_saved_place():
    from test_app_reading_027 import SOURCE_BOOK
    node = Node(name="selector-04221")
    record = node.add_work(SOURCE_BOOK, Identity.generate(),
                           title="Meu Livro", author="Ana Autora",
                           format="epub", license="Public domain")
    reader = Reader(node)
    page = reader.read_page(record.work_id).decode()
    anchors = [value for value, _mark in re.findall(
        r'<option value="([^"]+)"( selected)?>', page)]
    assert len(anchors) >= 2
    reader.reading.set(record.work_id, "reading", 10,
                       place=anchors[0], place_label="I")
    entry = reader.reading.get(record.work_id)
    entries, _total = reader._places_of(
        node.records_for(record.work_id),
        node.get_work(record.work_id), record.work_id)
    form = reader._chapter_mark_form(
        record.work_id, entries, entry, preselect=anchors[1])
    selected = [value for value, mark in re.findall(
        r'<option value="([^"]+)"( selected)?>', form) if mark]
    assert selected == [anchors[1]]


def _pdf_with_unservable_image():
    return book(
        [(b"BT (Texto da pagina) Tj ET q /Ruim Do Q",
          {b"Ruim": 30})],
        extra={30: image_obj(4, 3, b"/DeviceRGB", 8,
                             b"this is not a jpeg at all",
                             filter_name=b"DCTDecode")})


def test_extractor_counts_unshown_paintings():
    text = extract_pdf_text(_pdf_with_unservable_image())
    assert text.has_text
    assert text.images == []
    assert text.unshown_images == 1


def test_reader_names_the_omitted_images_instead_of_promising():
    node = Node(name="pdf-note-04221")
    record = node.add_work(_pdf_with_unservable_image(),
                           Identity.generate(), title="Com Gravura",
                           format="pdf", license="Public domain")
    page = Reader(node).read_page(record.work_id).decode()
    assert "could not be shown here" in page
    assert "shown where the page paints them" not in page
    assert "<img" not in page
