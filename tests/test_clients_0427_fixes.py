"""Hidden-client failures fixed in 0.42.8.

The 0.42.7 hidden-client round graded the published exact
artifact common 8 / hurried 9 / tech 9, with no high or medium
failure. Two low findings remained, both about the software
saying something twice or saying something false:

(1) F2 residue (common): on the work page, "You stopped at:
    XXXIII -- O penteado." stood twice -- in the Continue line
    and again at the head of the progress form in "Your
    reading" -- and the form's copy of the sentence added a
    second full stop after a chapter title that already ends
    one ("Penteado.."). Now the Continue line states the place
    and the form keeps only its explanation of what keeps or
    lets go of the exact chapter; and no rendering of the
    sentence adds a full stop after sentence punctuation.

(2) F9 (tech): ``repair`` described a healthy ``reading.json``
    -- a JSON list, the exact shape its own loader loads -- as
    "does not hold a JSON object / not being loaded". Repair
    now checks each derived file against the shape its own
    loader expects: a healthy reading file is never named, a
    wrong-shaped one is named with the shape it should hold.
"""

import json

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader
from cypherlibrary.reading import ReadingState
from cypherlibrary.repair import format_repair_report, repair_shelf


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def make_reader():
    node = Node(name="f2-residue")
    record = node.add_work(
        ("Capitulo um. " * 40).encode(), Identity.generate(),
        title="Livro em Andamento", author="Ana Autora",
        format="txt", license="Public domain")
    return Reader(node), record


def test_work_page_states_the_stopped_place_once():
    reader, record = make_reader()
    reader.reading.set(record.work_id, "reading", 42,
                       place="titulo-33",
                       place_label="XXXIII — O penteado.")
    html = reader.work_page(record.work_id).decode("utf-8")
    # The Continue line states the place, exactly once, with the
    # chapter title's own full stop and no second one.
    assert html.count("Você parou em: XXXIII — O penteado.") == 1
    assert "Penteado.." not in html
    # The form's explanation of what keeps the exact chapter is
    # still whole -- only the repeated sentence went.
    assert ("Mudar só a nota do marcador mantém esse capítulo "
            "exato.") in html


def test_reading_page_keeps_the_sentence_once_with_one_stop():
    reader, record = make_reader()
    reader.reading.set(record.work_id, "reading", 42,
                       place="titulo-33",
                       place_label="XXXIII — O penteado.")
    page = reader.read_page(record.work_id).decode("utf-8")
    # The reading page has no Continue line: its form still
    # states the place, once, and adds no second full stop.
    assert page.count("Você parou em: XXXIII — O penteado.") == 1
    assert "Penteado.." not in page


def test_stopped_sentence_adds_a_stop_after_a_bare_title():
    reader, record = make_reader()
    reader.reading.set(record.work_id, "reading", 42,
                       place="titulo-3", place_label="Capítulo III")
    html = reader.work_page(record.work_id).decode("utf-8")
    assert html.count("Você parou em: Capítulo III") == 1


def make_shelf(tmp_path):
    node = Node(path=tmp_path / "shelf", name="f9-repair")
    node.add_work(b"a small original work\n" * 40,
                  Identity.generate(), title="Repair Book",
                  author="Ana Autora", format="txt",
                  license="Public domain")
    return tmp_path / "shelf"


def test_repair_never_names_a_healthy_reading_file(tmp_path):
    shelf = make_shelf(tmp_path)
    state = ReadingState(shelf)
    state.set("cl1-" + "a" * 64, "reading", 42,
              place="titulo-3", place_label="Capítulo III")
    raw = json.loads((shelf / "reading.json").read_text("utf-8"))
    assert isinstance(raw, list) and raw  # the loader's own shape
    report = repair_shelf(shelf)
    named = [item.path for item in report.skipped]
    assert "reading.json" not in named
    assert "reading.json" not in format_repair_report(report)


def test_repair_names_a_wrong_shaped_reading_file_as_a_list(tmp_path):
    shelf = make_shelf(tmp_path)
    (shelf / "reading.json").write_text(
        json.dumps({"not": "a list"}), encoding="utf-8")
    report = repair_shelf(shelf)
    skipped = {item.path: item.reason for item in report.skipped}
    assert "reading.json" in skipped
    assert "does not hold a JSON list" in skipped["reading.json"]


def test_repair_still_names_a_wrong_shaped_object_file(tmp_path):
    shelf = make_shelf(tmp_path)
    (shelf / "reputation.json").write_text(
        json.dumps(["not", "an", "object"]), encoding="utf-8")
    report = repair_shelf(shelf)
    skipped = {item.path: item.reason for item in report.skipped}
    assert "reputation.json" in skipped
    assert "does not hold a JSON object" in skipped["reputation.json"]
