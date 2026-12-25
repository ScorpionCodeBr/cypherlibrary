"""Cycle 0342 regressions (hidden clients on 0.42.0, tech residuals
F3-4 and F2): ``stats`` read a damaged notes/holdings/reading file
as zero in silence, and ``repair --json`` reported
``summary.unrepairable: 0`` on a run whose exit code was 1 because
its only problem was a blocking skip.
"""
import json

from cypherlibrary import Identity, Node
from cypherlibrary.cli import main
from cypherlibrary.repair import repair_shelf


def make_shelf(tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    identity = Identity.generate()
    record = node.add_work(
        b"Era uma vez um livro de teste.\n" * 30, identity,
        title="Livro de Teste")
    return shelf, node, record


def test_stats_names_null_state_files(tmp_path, capsys):
    shelf, node, record = make_shelf(tmp_path)
    for name in ("notes.json", "holdings.json", "reading.json"):
        (shelf / name).write_text("null", encoding="utf-8")
    assert main(["--data", str(shelf), "stats"]) == 0
    out = capsys.readouterr().out
    for name in ("notes.json", "holdings.json", "reading.json"):
        assert name in out
    assert "Atenção" in out
    assert "doctor" in out


def test_stats_names_wrong_shape_and_unparseable(tmp_path, capsys):
    shelf, node, record = make_shelf(tmp_path)
    (shelf / "notes.json").write_text('{"x": 1}', encoding="utf-8")
    (shelf / "reading.json").write_text("LIXO {{{", encoding="utf-8")
    (shelf / "holdings.json").write_text("{}", encoding="utf-8")
    assert main(["--data", str(shelf), "stats"]) == 0
    out = capsys.readouterr().out
    assert "notes.json" in out
    assert "reading.json" in out
    assert "holdings.json" not in out.split("Detalhe técnico")[0]


def test_stats_quiet_on_healthy_shelf(tmp_path, capsys):
    shelf, node, record = make_shelf(tmp_path)
    assert main(["--data", str(shelf), "stats"]) == 0
    out = capsys.readouterr().out
    assert "Atenção" not in out


def test_repair_json_summary_problems_match_exit_code(tmp_path):
    shelf, node, record = make_shelf(tmp_path)
    # A central list file holding null: repair skips it, blocking.
    (shelf / "records.json").write_text("null", encoding="utf-8")
    report = repair_shelf(shelf)
    summary = report.summary()
    assert report.exit_code == 1
    assert summary["unrepairable"] == 0  # the old, misleading count
    assert summary["problems"] == 1
    assert summary["problems"] == report.unfixable_count
    assert summary["blocking_skipped"] == sum(
        1 for item in report.skipped if item.blocking)
    payload = json.loads(json.dumps(report.to_dict()))
    assert payload["summary"]["problems"] == summary["problems"]
    assert payload["exit_code"] == report.exit_code


def test_repair_manifests_null_counts_once(tmp_path):
    # manifests.json holding null was counted twice for one file:
    # the blocking skip for the file plus a per-work "pinned but
    # no manifest" issue that is the same root cause echoed.
    shelf, node, record = make_shelf(tmp_path)
    (shelf / "manifests.json").write_text("null", encoding="utf-8")
    report = repair_shelf(shelf)
    assert report.exit_code == 1
    assert report.summary()["problems"] == 1
    assert report.summary()["blocking_skipped"] == 1


def test_doctor_pt_suggestion_names_derived_file(tmp_path):
    from cypherlibrary.doctor import audit_shelf
    shelf, node, record = make_shelf(tmp_path)
    (shelf / "holdings.json").write_text("null", encoding="utf-8")
    (shelf / "reading.json").write_text("null", encoding="utf-8")
    report = audit_shelf(shelf)
    pts = [f.suggestion_pt for f in report.findings
           if f.suggestion_pt]
    assert any("holdings.json" in text for text in pts)
    assert any("reading.json" in text for text in pts)


def test_repair_json_summary_healthy(tmp_path):
    shelf, node, record = make_shelf(tmp_path)
    report = repair_shelf(shelf)
    assert report.exit_code == 0
    assert report.summary()["problems"] == 0
    assert report.summary()["blocking_skipped"] == 0
