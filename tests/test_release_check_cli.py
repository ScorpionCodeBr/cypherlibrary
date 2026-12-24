"""CLI exposure of release_check: check-release (staged for 0.34.0).

Regression for the reconcile finding of 2026-12-24: release_check
existed only as a library, so the ordinary user had no command to
run it. The command is offline, fail-closed, and never opens a shelf.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from cypherlibrary import __version__, cli
from cypherlibrary.release_check import MAX_MANIFEST_BYTES, load_manifest_file


def _manifest(tmp_path: Path, data: bytes | None = None) -> Path:
    art = tmp_path / "cypherlibrary.pyz"
    if data is not None:
        art.write_bytes(data)
    manifest = {
        "version": "99.0.0",
        "artifacts": {
            "cypherlibrary.pyz": hashlib.sha256(data or b"").hexdigest()
        },
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_check_release_reports_update_and_matching_artifact(tmp_path, capsys):
    data = b"artefato-teste"
    manifest = _manifest(tmp_path, data)
    shelf = tmp_path / "shelf"
    code = cli.main([
        "--data", str(shelf), "check-release", str(manifest),
        "--artifact", str(tmp_path / "cypherlibrary.pyz"),
    ])
    out = capsys.readouterr().out
    assert code == 0
    assert __version__ in out
    assert "99.0.0" in out
    assert "Artefato confere" in out
    assert not shelf.exists()  # the shelf is never opened or created


def test_check_release_mismatched_artifact_exits_1(tmp_path, capsys):
    manifest = _manifest(tmp_path, b"original")
    (tmp_path / "cypherlibrary.pyz").write_bytes(b"adulterado")
    code = cli.main([
        "--data", str(tmp_path / "shelf"), "check-release", str(manifest),
        "--artifact", str(tmp_path / "cypherlibrary.pyz"),
    ])
    out = capsys.readouterr().out
    assert code == 1
    assert "NÃO CONFERE" in out


def test_check_release_json_and_no_update(tmp_path, capsys):
    manifest = tmp_path / "m.json"
    manifest.write_text(json.dumps({"version": __version__}), encoding="utf-8")
    code = cli.main([
        "--data", str(tmp_path / "shelf"), "check-release",
        str(manifest), "--json",
    ])
    result = json.loads(capsys.readouterr().out)
    assert code == 0
    assert result["update_available"] is False
    assert result["artifact_checked"] is False


@pytest.mark.parametrize("payload", [
    b"not json",
    b"[1, 2, 3]",
    b'{"version": 3}',
])
def test_check_release_refuses_bad_manifests(tmp_path, capsys, payload):
    manifest = tmp_path / "m.json"
    manifest.write_bytes(payload)
    code = cli.main([
        "--data", str(tmp_path / "shelf"), "check-release", str(manifest),
    ])
    assert code == 1
    assert "recusada" in capsys.readouterr().err


def test_check_release_refuses_symlink_and_oversized_manifest(tmp_path):
    target = _manifest(tmp_path, b"x")
    link = tmp_path / "link.json"
    link.symlink_to(target)
    with pytest.raises(ValueError):
        load_manifest_file(link)
    big = tmp_path / "big.json"
    big.write_bytes(b" " * (MAX_MANIFEST_BYTES + 1))
    with pytest.raises(ValueError):
        load_manifest_file(big)
    missing = tmp_path / "missing.json"
    code = cli.main([
        "--data", str(tmp_path / "shelf"), "check-release", str(missing),
    ])
    assert code == 1
