"""Cycle 2312 (0.40.14): doctor names derived state files whose
top-level JSON is the wrong shape.

Hidden clients on 0.40.13 (tech F1, confirming the named queue item
from 0.40.11) found holdings.json holding null, [], 42 or a string
all passed doctor with "OK: no problems or warnings" -- the file
parses as JSON, so the parse-only derived check never named it,
while the holdings loader silently loads empty from anything that
is not a JSON object. Every derived loader expects an object at
the top, so doctor now names the wrong shape for each of them.
"""

import json

from cypherlibrary.doctor import audit_shelf


def _shelf(tmp_path):
    shelf = tmp_path / "shelf"
    shelf.mkdir()
    return shelf


def _warnings_for(report, filename):
    return [finding for finding in report.warnings
            if filename in finding.message]


def test_doctor_names_holdings_with_wrong_top_level_shape(tmp_path):
    shelf = _shelf(tmp_path)
    for raw in ("null", "[]", "42", '"x"', "[1, 2]"):
        (shelf / "holdings.json").write_text(raw, encoding="utf-8")
        report = audit_shelf(shelf)
        found = _warnings_for(report, "holdings.json")
        assert found, f"holdings.json={raw} passed doctor silently"
        assert "JSON object" in found[0].message
        assert found[0].suggestion_pt  # Portuguese way back present


def test_doctor_names_display_with_wrong_top_level_shape(tmp_path):
    shelf = _shelf(tmp_path)
    (shelf / "display.json").write_text("[]", encoding="utf-8")
    report = audit_shelf(shelf)
    assert _warnings_for(report, "display.json")


def test_doctor_accepts_holdings_object_and_absent_file(tmp_path):
    shelf = _shelf(tmp_path)
    report = audit_shelf(shelf)
    assert not _warnings_for(report, "holdings.json")
    (shelf / "holdings.json").write_text(
        json.dumps({"cl1-abc": {}}), encoding="utf-8")
    report = audit_shelf(shelf)
    assert not _warnings_for(report, "holdings.json")


def _problems_for(report, filename):
    return [finding for finding in report.problems
            if filename in finding.message]


def test_doctor_names_null_in_fail_closed_files(tmp_path):
    # Tech F1 on 0.40.13: trust/policy/declined holding the JSON
    # value null got a clean doctor report while the shelf itself
    # refused to start on them (fail-closed loaders).
    shelf = _shelf(tmp_path)
    for filename in ("trust.json", "policy.json", "declined.json"):
        (shelf / filename).write_text("null", encoding="utf-8")
        report = audit_shelf(shelf)
        found = _problems_for(report, filename)
        assert found, f"{filename}=null passed doctor silently"
        assert "null" in found[0].message
        (shelf / filename).unlink()


def test_doctor_names_null_pinned_and_wrong_follows(tmp_path):
    shelf = _shelf(tmp_path)
    (shelf / "pinned.json").write_text("null", encoding="utf-8")
    report = audit_shelf(shelf)
    assert _problems_for(report, "pinned.json")
    (shelf / "pinned.json").unlink()
    # follows.json was not read by any doctor check at all.
    (shelf / "follows.json").write_text("7", encoding="utf-8")
    report = audit_shelf(shelf)
    assert _problems_for(report, "follows.json")
    (shelf / "follows.json").write_text(
        json.dumps(["not-a-key"]), encoding="utf-8")
    report = audit_shelf(shelf)
    assert _problems_for(report, "follows.json")


def test_doctor_accepts_valid_fail_closed_files(tmp_path):
    shelf = _shelf(tmp_path)
    (shelf / "declined.json").write_text("[]", encoding="utf-8")
    (shelf / "follows.json").write_text("[]", encoding="utf-8")
    (shelf / "pinned.json").write_text("[]", encoding="utf-8")
    report = audit_shelf(shelf)
    for filename in ("declined.json", "follows.json", "pinned.json",
                     "trust.json", "policy.json"):
        assert not _problems_for(report, filename), filename


def test_doctor_still_names_unreadable_holdings_once(tmp_path):
    shelf = _shelf(tmp_path)
    (shelf / "holdings.json").write_text("{not json", encoding="utf-8")
    report = audit_shelf(shelf)
    found = [finding for finding in report.findings
             if "holdings.json" in finding.message]
    assert len(found) == 1  # the parse finding, no duplicate shape one
