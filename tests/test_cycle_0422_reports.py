"""Oversize refusals must not report a truncated read as the
file's size (hidden clients on 0.42.1/0.42.2, tech C1).

The CLI reads at most cap+1 bytes of an operator-named file, so
``len(data)`` inside the parsers is a floor, not the size. The old
messages dressed that floor up as the real size ("directory file
is 4194305 bytes" for a 6 MiB file). The refusal now reports the
cap and the guaranteed floor ("at least N bytes long"), which is
true whether the caller passed a capped read or the whole file.
Accept/reject behaviour is unchanged.
"""

import re

import pytest

from cypherlibrary.cli import main
from cypherlibrary.fetchlist import MAX_LIST_BYTES, parse_fetch_list
from cypherlibrary.peers import (
    MAX_DIRECTORY_BYTES,
    DirectoryError,
    parse_directory,
)
from cypherlibrary.fetchlist import FetchListError


def test_directory_capped_read_reports_cap_and_floor_not_fake_size():
    data = b"x" * (MAX_DIRECTORY_BYTES + 1)  # what the CLI passes
    with pytest.raises(DirectoryError) as caught:
        parse_directory(data)
    message = str(caught.value)
    assert f"exceeds the cap of {MAX_DIRECTORY_BYTES} bytes" in message
    assert f"at least {MAX_DIRECTORY_BYTES + 1} bytes long" in message
    assert not re.search(r"is \d+ bytes[;,]", message)


def test_directory_full_bytes_report_their_real_floor():
    size = MAX_DIRECTORY_BYTES + 12_345
    with pytest.raises(DirectoryError) as caught:
        parse_directory(b"x" * size)
    message = str(caught.value)
    assert f"at least {size} bytes long" in message


def test_fetch_list_capped_read_reports_cap_and_floor_not_fake_size():
    data = b"x" * (MAX_LIST_BYTES + 1)  # what the CLI passes
    with pytest.raises(FetchListError) as caught:
        parse_fetch_list(data)
    message = str(caught.value)
    assert f"exceeds the cap of {MAX_LIST_BYTES} bytes" in message
    assert f"at least {MAX_LIST_BYTES + 1} bytes long" in message
    assert not re.search(r"is \d+ bytes[;,]", message)


def test_fetch_list_full_bytes_report_their_real_floor():
    size = MAX_LIST_BYTES + 54_321
    with pytest.raises(FetchListError) as caught:
        parse_fetch_list(b"x" * size)
    message = str(caught.value)
    assert f"at least {size} bytes long" in message


def test_cli_import_directory_giant_file_never_claims_capped_size(
        tmp_path, capsys):
    giant = tmp_path / "giant-directory.json"
    giant.write_bytes(b"x" * (6 * 1024 * 1024 + 123))
    shelf = tmp_path / "shelf"
    code = main(["--data", str(shelf), "import-directory",
                 str(giant)])
    captured = capsys.readouterr()
    assert code == 1
    combined = captured.out + captured.err
    assert "is 4194305 bytes" not in combined
    assert f"exceeds the cap of {MAX_DIRECTORY_BYTES} bytes" in combined
    assert "at least 4194305 bytes long" in combined


def _shelf_with_progress(tmp_path):
    from cypherlibrary import Identity, Node
    from cypherlibrary.reading import ReadingState

    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    record = node.add_work(b"um livro de teste\n" * 20,
                           Identity.generate(), title="Livro Teste")
    ReadingState(shelf).set(record.work_id, "reading", 42,
                            "parei aqui")
    return shelf


def test_healthy_reading_json_is_not_named_damaged(tmp_path):
    """The reading file LIV itself writes is a JSON list; stats
    and doctor must not call their own format damaged (hidden
    clients on 0.42.2, hurried extra finding)."""
    import json

    from cypherlibrary.cli import _damaged_stats_state_files
    from cypherlibrary.doctor import audit_shelf

    shelf = _shelf_with_progress(tmp_path)
    raw = json.loads((shelf / "reading.json").read_text())
    assert isinstance(raw, list) and len(raw) == 1
    assert _damaged_stats_state_files(shelf) == []
    report = audit_shelf(shelf)
    assert not [f for f in report.findings
                if "reading.json" in f.message]


def test_reading_json_with_wrong_top_level_shape_is_named(tmp_path):
    import json

    from cypherlibrary.cli import _damaged_stats_state_files
    from cypherlibrary.doctor import audit_shelf

    shelf = _shelf_with_progress(tmp_path)
    (shelf / "reading.json").write_text(json.dumps({"x": 123}))
    damaged = _damaged_stats_state_files(shelf)
    assert [name for name, _ in damaged] == ["reading.json"]
    report = audit_shelf(shelf)
    assert any("reading.json should hold a JSON list" in f.message
               for f in report.findings)


def test_doctor_counts_junk_entries_inside_a_reading_list(tmp_path):
    import json

    from cypherlibrary.doctor import audit_shelf

    shelf = _shelf_with_progress(tmp_path)
    raw = json.loads((shelf / "reading.json").read_text())
    raw.append({"bogus": True})
    raw.append(42)
    (shelf / "reading.json").write_text(json.dumps(raw))
    report = audit_shelf(shelf)
    assert any("reading.json holds 2 entries" in f.message
               for f in report.findings)


def test_cli_fetch_list_giant_file_never_claims_capped_size(
        tmp_path, capsys):
    giant = tmp_path / "giant-list.json"
    giant.write_bytes(b" " * (5 * 1024 * 1024 + 77))
    shelf = tmp_path / "shelf"
    code = main(["--data", str(shelf), "fetch-list", str(giant)])
    captured = capsys.readouterr()
    assert code == 1
    combined = captured.out + captured.err
    assert "is 4194305 bytes" not in combined
    assert f"exceeds the cap of {MAX_LIST_BYTES} bytes" in combined
    assert "at least 4194305 bytes long" in combined
