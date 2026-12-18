"""The terminal says what it discarded, and an ancient year keeps
its sign.

Hidden-client findings (2026-12-18): the window's batch report names
a producer placeholder ("Unknown") and why it was not signed, but an
EPUB added singly in the terminal entered without an author in
silence, and the terminal folder plan was just as quiet.  Measuring
the year doors found worse: a file dated "44 a.C." was signed as
AD 44 (the era was dropped, not read), ``--year 0`` was accepted by
the terminal though the window and the metadata reader refuse it, a
year outside the record's bounds was blamed on control characters,
and 2099 entered without a word.

The signed record already carries a negative year (-5000 to 2200),
search filters and the year sort already order it, so nothing about
the format changes here: the metadata reader reads the era a file
states, the signing door refuses year 0 and names the bounds, and a
future year is warned about, never refused -- a work can be dated
ahead on purpose.  Year 0 stays valid on *ingest*: records signed
with it before this door closed must not vanish from shelves that
hold them.
"""

import io
import time
import zipfile

import pytest

from cypherlibrary.bulk import plan_bulk_import
from cypherlibrary.cli import main
from cypherlibrary.identity import Identity
from cypherlibrary.metadata import extract_epub_metadata
from cypherlibrary.node import Node
from cypherlibrary.search import SearchFilters


def make_epub(title="Obra Real", creator="Autora Real", date=""):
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


def records(tmp_path):
    return list(Node(name="check", path=tmp_path / "shelf").records.values())


def add_epub(tmp_path, capsys, data, *extra, name="book.epub"):
    path = tmp_path / name
    path.write_bytes(data)
    code = main(["--data", str(tmp_path / "shelf"), "add", str(path),
                 "--use-epub-metadata", *extra])
    return code, capsys.readouterr()


# --- a placeholder is discarded out loud, never in silence ------------

def test_single_add_names_the_discarded_author_placeholder(
        tmp_path, capsys):
    code, said = add_epub(
        tmp_path, capsys, make_epub("Obra Real", "Unknown", "2006"))
    assert code == 0, said
    assert '"Unknown"' in said.out
    assert "placeholder" in said.out
    assert "without an author" in said.out
    (record,) = records(tmp_path)
    assert record.author == "" and record.year == 2006


def test_a_typed_author_stands_and_the_placeholder_is_still_named(
        tmp_path, capsys):
    code, said = add_epub(
        tmp_path, capsys, make_epub("Obra Real", "Unknown"),
        "--author", "Autora Digitada")
    assert code == 0, said
    assert '"Unknown"' in said.out and "placeholder" in said.out
    assert "without an author" not in said.out
    (record,) = records(tmp_path)
    assert record.author == "Autora Digitada"


def test_nothing_typed_is_filtered_even_that_very_word(tmp_path, capsys):
    # The standing rule: only what a file states is judged.
    code, _ = add_epub(tmp_path, capsys, make_epub("Obra Real", "Unknown"),
                       "--author", "Unknown")
    assert code == 0
    (record,) = records(tmp_path)
    assert record.author == "Unknown"


def test_anonymous_is_a_claim_and_gets_no_placeholder_note(
        tmp_path, capsys):
    code, said = add_epub(tmp_path, capsys, make_epub("Cartas", "Anônimo"))
    assert code == 0, said
    assert "placeholder" not in said.out
    (record,) = records(tmp_path)
    assert record.author == "Anônimo"


def test_single_add_refusal_names_the_placeholder_title(tmp_path, capsys):
    code, said = add_epub(tmp_path, capsys, make_epub("untitled", "Autora"))
    assert code == 1
    assert '"untitled"' in said.err and "placeholder" in said.err
    assert "--title" in said.err
    assert records(tmp_path) == []


def test_a_typed_title_over_a_placeholder_is_named_and_kept(
        tmp_path, capsys):
    code, said = add_epub(tmp_path, capsys, make_epub("untitled", "Autora"),
                          "--title", "untitled")
    assert code == 0, said
    assert "placeholder" in said.out
    (record,) = records(tmp_path)
    assert record.title == "untitled"  # typed, so it stands


def test_single_pdf_add_names_the_discarded_placeholder_too(
        tmp_path, capsys):
    path = tmp_path / "paper.pdf"
    path.write_bytes(
        b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\n"
        b"endobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\n"
        b"endobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R "
        b"/MediaBox [0 0 612 792] >>\nendobj\n"
        b"5 0 obj\n<< /Title (Obra PDF) /Author (Unknown) >>\n"
        b"endobj\ntrailer\n<< /Size 6 /Root 1 0 R /Info 5 0 R >>\n"
        b"%%EOF\n")
    assert main(["--data", str(tmp_path / "shelf"), "add", str(path),
                 "--use-pdf-metadata"]) == 0
    out = capsys.readouterr().out
    assert '"Unknown"' in out and "without an author" in out
    (record,) = records(tmp_path)
    assert record.author == ""


def test_the_folder_plan_names_placeholders_years_and_the_future(
        tmp_path, capsys):
    folder = tmp_path / "books"
    folder.mkdir()
    (folder / "x.epub").write_bytes(make_epub("Obra Real", "Unknown", "2006"))
    (folder / "u.epub").write_bytes(make_epub("untitled", "Autora"))
    (folder / "bc.epub").write_bytes(
        make_epub("Comentários", "César", "44 a.C."))
    (folder / "f.epub").write_bytes(make_epub("Futura", "Autora", "2099"))

    plan = plan_bulk_import(folder)
    ready = {item.title: item for item in plan.ready}
    assert ready["Comentários"].year == -44  # not AD 44
    assert any('"Unknown"' in note and "placeholder" in note
               for note in ready["Obra Real"].notes)
    assert any("2099" in note and "future" in note
               for note in ready["Futura"].notes)
    (skipped,) = plan.skipped
    assert '"untitled"' in skipped.reason
    assert "placeholder" in skipped.reason

    assert main(["--data", str(tmp_path / "shelf"),
                 "add-many", str(folder)]) == 0
    out = capsys.readouterr().out
    assert "44 BC" in out and "(-44)" not in out
    assert '"Unknown"' in out and "2099" in out and "future" in out
    assert records(tmp_path) == []  # a plan still signs nothing


# --- the era a file states ---------------------------------------------

@pytest.mark.parametrize("date,year", [
    ("44 a.C.", -44), ("44 a. C.", -44), ("500 a.C", -500),
    ("44 BC", -44), ("44 B.C.", -44), ("c. 500 BCE", -500),
    ("44 antes de Cristo", -44),
    ("0044-03-15 a.C.", -44),   # a full date, era at the end
    ("400-350 BC", -400),       # a range: its first year, its era
    ("400–350 a.C.", -400),
    ("-44 BC", -44),            # already signed: never flipped back
    ("-0044", -44), ("-0044-03-15", -44), ("-5000", -5000),
    ("44 d.C.", 44), ("44 AD", 44), ("44 CE", 44),
    ("1899-01-01", 1899), ("2026", 2026),
    # The era belongs to the year it follows, not to any year in
    # the same field: a reprint is dated by the reprint.
    ("2020 reprint of a 44 BC text", 2020),
    ("0000", None), ("0 BC", None),
    ("6000 BC", None),          # outside the record's bounds
    ("2201", None),
])
def test_a_file_date_keeps_its_era(date, year):
    assert extract_epub_metadata(
        make_epub("Obra", "A", date=date)).year == year


# --- the terminal's own year door ---------------------------------------

def add_text(tmp_path, capsys, year, title="Obra"):
    path = tmp_path / f"{title}.txt"
    path.write_text(f"{title}\n", encoding="utf-8")
    code = main(["--data", str(tmp_path / "shelf"), "add", str(path),
                 "--title", title, "--author", "A", "--year", str(year)])
    return code, capsys.readouterr()


def test_a_bc_year_round_trips_through_search_and_filters(
        tmp_path, capsys):
    code, said = add_text(tmp_path, capsys, -44, "Comentários")
    assert code == 0, said
    (record,) = records(tmp_path)
    assert record.year == -44 and record.verify()
    assert SearchFilters(year_to=-1).matches(record)
    assert not SearchFilters(year_from=1).matches(record)

    assert main(["--data", str(tmp_path / "shelf"),
                 "search", "Comentários"]) == 0
    out = capsys.readouterr().out
    assert "(44 BC)" in out and "(-44)" not in out
    assert main(["--data", str(tmp_path / "shelf"), "search",
                 "--year-to", "-1"]) == 0
    assert "Comentários" in capsys.readouterr().out


@pytest.mark.parametrize("year,words", [
    (0, "no year 0"),
    (2201, "2200"),
    (-5001, "-5000"),
    (9999, "2200"),
])
def test_an_unstatable_year_is_refused_by_name(tmp_path, capsys,
                                               year, words):
    code, said = add_text(tmp_path, capsys, year)
    assert code == 1
    assert words in said.err
    # Never again blamed on the title's characters.
    assert "control" not in said.err
    assert records(tmp_path) == []


def test_year_zero_already_signed_still_verifies_on_ingest():
    # Closing the signing door must not invalidate records other
    # shelves signed through it while it stood open.
    node = Node(name="old")
    record = node.add_work(b"old bytes\n", Identity.generate(),
                           title="Velha", year=0, format="txt")
    assert record.validate() and record.verify()


def test_a_future_year_is_warned_about_and_signed_as_stated(
        tmp_path, capsys):
    code, said = add_text(tmp_path, capsys, 2099, "Futura")
    assert code == 0, said  # a warning, never a refusal
    assert "2099" in said.err and "future" in said.err
    (record,) = records(tmp_path)
    assert record.year == 2099


def test_next_year_and_an_ancient_year_get_no_future_warning(
        tmp_path, capsys):
    # A book announced for next year is ordinary publishing.
    code, said = add_text(tmp_path, capsys,
                          time.gmtime().tm_year + 1, "Anunciada")
    assert code == 0 and "future" not in said.err
    code, said = add_text(tmp_path, capsys, -44, "Antiga")
    assert code == 0 and "future" not in said.err
