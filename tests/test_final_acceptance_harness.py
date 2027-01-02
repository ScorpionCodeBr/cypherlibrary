"""Light tests for the final-acceptance harness itself.

These never run the acceptance flow inside pytest; they only check
the harness's reporting logic and embedded fixture, so the suite
stays fast. The real run is ``scripts/final_acceptance.py``.
"""

import hashlib
import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "final_acceptance.py"


def load_harness():
    spec = importlib.util.spec_from_file_location("final_acceptance", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_embedded_work_id_is_its_sha256():
    harness = load_harness()
    assert harness.WORK_ID == "cl1-" + hashlib.sha256(
        harness.WORK_BYTES).hexdigest()
    assert b"no single shelf is the library" in harness.WORK_BYTES


def test_report_counts_and_summary():
    harness = load_harness()
    report = harness.Report()
    assert report.add("a", True, "ok") is True
    assert report.add("b", False, "broke") is False
    report.skip("c", "rehearsal")
    assert harness.summarize(report.checks) == (1, 1, 1)
    summary = harness.format_summary(report.checks)
    assert "1 passed, 1 failed, 1 skipped" in summary
    assert "- b: broke" in summary
    assert "does not by itself declare v1.0 done" in summary


def test_theme_markers_match_the_current_palette():
    harness = load_harness()
    current = (
        "body{--paper:#f7f9f8;--mast:#06231a;--gold:#b08a2e;"
        "font-family:Georgia,serif}"
        "body.theme-dark{--paper:#050f0b;--gold:#c9a959}"
    )
    markers = harness.theme_markers(current)
    assert all(markers.values()), markers


def test_theme_markers_reject_the_old_dark_gold_palette():
    harness = load_harness()
    old = "body.theme-dark{--paper:#14100b;--gold:#c9a227;Georgia,serif}"
    markers = harness.theme_markers(old)
    assert not all(markers.values()), markers
    assert markers["clean white paper"] is False
    assert markers["brass accent"] is False


def test_theme_markers_require_the_dark_swap():
    harness = load_harness()
    no_dark = (
        "body{--paper:#f7f9f8;--mast:#06231a;--gold:#b08a2e;"
        "font-family:Georgia,serif}"
    )
    assert harness.theme_markers(no_dark)["dark emerald swap"] is False


def test_free_port_returns_a_port():
    harness = load_harness()
    port = harness.free_port()
    assert 0 < port < 65536
