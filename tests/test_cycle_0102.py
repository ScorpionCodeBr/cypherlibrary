"""Cycle 0102: a central state file holding the JSON value null
must not soften repair's verdict.

Hidden clients on 0.40.16 (tech A1/M1/M2): doctor reproved every
central file truncated to null (exit 1), but repair answered
"nothing to repair", ok, exit 0 -- for trust.json and policy.json
it did not even name the file (read_state returns None for an
absent file and for a file whose value IS null, and the
fail-closed check only looked at non-None values), and for the
central list files it named the file in a non-blocking skip, so
the exit code still said fine while the same file holding 7 or
"x" came back unrepairable. Null was a special case that
loosened the verdict. Doctor also reported a note whose
signature no longer verifies without naming notes.json.
"""

import json

from cypherlibrary import Identity, Node
from cypherlibrary.doctor import audit_shelf
from cypherlibrary.notes import SignedNote
from cypherlibrary.repair import repair_shelf

DATA = b"a small original work for the cycle 0102 tests\n" * 40

CENTRAL_LISTS = (
    "records.json", "collections.json", "peers.json",
    "pinned.json", "notes.json", "declined.json", "pledges.json",
    "key_statements.json", "follows.json", "manifests.json",
    "pending.json", "holder_statements.json",
)


def make_shelf(tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    identity = Identity.generate()
    record = node.add_work(DATA, identity, title="Cycle Book")
    return shelf, node, identity, record


def test_repair_names_trust_and_policy_holding_null(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    for filename in ("trust.json", "policy.json"):
        (shelf / filename).write_text("null", encoding="utf-8")
        report = repair_shelf(shelf)
        assert report.exit_code == 1, filename
        assert not report.ok
        named = [i for i in report.unrepairable
                 if filename in i.message]
        assert named, (filename, report.unrepairable,
                       report.skipped)
        # Repair never rewrites operator choices.
        assert (shelf / filename).read_text(
            encoding="utf-8") == "null"
        # Doctor agrees, and names the same file.
        doc = audit_shelf(shelf)
        assert doc.exit_code == 1
        assert any(filename in f.message for f in doc.findings)
        (shelf / filename).unlink()


def test_repair_null_in_a_central_list_file_blocks(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    for filename in CENTRAL_LISTS:
        (shelf / filename).write_text("null", encoding="utf-8")
        report = repair_shelf(shelf)
        assert report.exit_code == 1, (
            filename, report.skipped, report.unrepairable)
        named = [s for s in report.skipped
                 if s.path == filename and s.blocking] or \
            [i for i in report.unrepairable
             if filename in i.message]
        assert named, (filename, report.skipped,
                       report.unrepairable)
        assert (shelf / filename).read_text(
            encoding="utf-8") == "null"
        (shelf / filename).unlink()


def test_repair_derived_null_stays_a_non_blocking_skip(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    (shelf / "reading.json").write_text("null", encoding="utf-8")
    report = repair_shelf(shelf)
    assert report.exit_code == 0
    assert any(s.path == "reading.json" and not s.blocking
               for s in report.skipped)


def test_doctor_names_notes_json_for_an_unverifying_note(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    note = SignedNote(work_id=record.work_id,
                      text="worth keeping", kind="comment")
    note.sign_with(identity)
    node.add_note(note)
    entries = json.loads((shelf / "notes.json").read_text(
        encoding="utf-8"))
    entries[0]["text"] = "words the signer never signed"
    (shelf / "notes.json").write_text(json.dumps(entries),
                                      encoding="utf-8")
    report = audit_shelf(shelf)
    assert report.exit_code == 1
    assert any("notes.json" in f.message and "verify" in f.message
               for f in report.findings)
