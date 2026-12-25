"""Cycle 0032: doctor sees notes.json, and repair names a central
list file it skipped because the file holds null.

Hidden clients on 0.40.13 (tech F3/F4): notes.json had no shape
check anywhere -- doctor never read it, repair never read it --
and a central list file truncated to the JSON value null made
repair answer "nothing to repair" without naming the file, while
doctor called the same file a problem. The shelf itself loses no
book either way (notes are signed words about books, and repair
never rewrites signed material); the failure was honesty of the
two reports an operator compares.
"""

import json

from cypherlibrary import Identity, Node
from cypherlibrary.doctor import audit_shelf
from cypherlibrary.notes import SignedNote
from cypherlibrary.repair import repair_shelf

DATA = b"a small original work for the cycle 0032 tests\n" * 40


def make_shelf(tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    identity = Identity.generate()
    record = node.add_work(DATA, identity, title="Cycle Book")
    return shelf, node, identity, record


def add_real_note(node, identity, record):
    note = SignedNote(work_id=record.work_id, text="worth keeping",
                      kind="comment")
    note.sign_with(identity)
    node.add_note(note)
    return note


def test_doctor_counts_a_healthy_signed_note(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    add_real_note(node, identity, record)
    report = audit_shelf(shelf)
    assert report.ok, report.findings
    assert report.summary["notes"] == 1
    assert report.summary["notes_invalid"] == 0


def test_doctor_names_notes_json_with_the_wrong_shape(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    add_real_note(node, identity, record)
    for content in ("null", "7", '"x"', "{}"):
        (shelf / "notes.json").write_text(content, encoding="utf-8")
        report = audit_shelf(shelf)
        named = [f for f in report.findings
                 if "notes.json" in f.message]
        assert named, (content, report.findings)
        assert report.exit_code == 1


def test_doctor_names_a_note_whose_signature_no_longer_verifies(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    add_real_note(node, identity, record)
    entries = json.loads((shelf / "notes.json").read_text(
        encoding="utf-8"))
    entries[0]["text"] = "words the signer never signed"
    (shelf / "notes.json").write_text(json.dumps(entries),
                                      encoding="utf-8")
    report = audit_shelf(shelf)
    assert report.exit_code == 1
    assert report.summary["notes"] == 0
    assert report.summary["notes_invalid"] == 1
    assert any("note" in f.message and "verify" in f.message
               for f in report.findings)


def test_repair_names_a_central_list_file_holding_null(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    for filename in ("records.json", "collections.json",
                     "peers.json", "pinned.json", "notes.json"):
        (shelf / filename).write_text("null", encoding="utf-8")
        report = repair_shelf(shelf)
        named = [s for s in report.skipped if s.path == filename]
        assert named, (filename, report.skipped, report.unrepairable)
        assert "null" in named[0].reason
        # Repair never rewrites the file it named.
        assert (shelf / filename).read_text(
            encoding="utf-8") == "null"


def test_repair_names_notes_that_no_longer_verify(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    add_real_note(node, identity, record)
    entries = json.loads((shelf / "notes.json").read_text(
        encoding="utf-8"))
    entries[0]["text"] = "words the signer never signed"
    (shelf / "notes.json").write_text(json.dumps(entries),
                                      encoding="utf-8")
    report = repair_shelf(shelf)
    assert any("notes.json" in issue.message
               for issue in report.unrepairable)
    # The signed words stay exactly as they were.
    assert json.loads((shelf / "notes.json").read_text(
        encoding="utf-8"))[0]["text"] == "words the signer never signed"


def test_repair_names_follows_and_manifests_holding_null(tmp_path):
    # Hidden clients on 0.40.15 (tech F3/F5): follows.json was not
    # read by repair at all, and manifests.json holding null was
    # answered only by a downstream symptom, never by name.
    shelf, node, identity, record = make_shelf(tmp_path)
    for filename in ("follows.json", "manifests.json"):
        (shelf / filename).write_text("null", encoding="utf-8")
        report = repair_shelf(shelf)
        named = [s for s in report.skipped if s.path == filename]
        assert named, (filename, report.skipped, report.unrepairable)
        assert (shelf / filename).read_text(
            encoding="utf-8") == "null"


def test_repair_names_follows_entries_that_are_not_curator_keys(
        tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    (shelf / "follows.json").write_text('["not-a-key"]',
                                       encoding="utf-8")
    report = repair_shelf(shelf)
    assert any("follows.json" in issue.message
               for issue in report.unrepairable)


def test_repair_names_derived_files_with_the_wrong_shape(tmp_path):
    # Tech F4 on 0.40.15: a derived file that parses but is not a
    # JSON object was named by doctor and never by repair. Since
    # 0.42.8 (tech F9 on 0.42.7) the named shape is the one each
    # file's own loader expects: reading.json holds a list, the
    # others an object -- a healthy list-shaped reading file is
    # the F9 case and is never named at all.
    shelf, node, identity, record = make_shelf(tmp_path)
    for filename, shape in (("reading.json", "JSON list"),
                            ("fulltext_index.json", "JSON object"),
                            ("reputation.json", "JSON object")):
        (shelf / filename).write_text("null", encoding="utf-8")
        report = repair_shelf(shelf)
        named = [s for s in report.skipped if s.path == filename]
        assert named, (filename, report.skipped)
        assert shape in named[0].reason


def test_repair_stays_quiet_about_an_absent_notes_file(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    notes_file = shelf / "notes.json"
    if notes_file.exists():
        notes_file.unlink()
    report = repair_shelf(shelf)
    assert not [s for s in report.skipped if s.path == "notes.json"]
    assert not [i for i in report.unrepairable
                if "notes.json" in i.message]
