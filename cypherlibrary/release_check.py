"""Verificador offline-first de versão e integridade de release do CypherLibrary (LIV).

Nunca acessa a rede: compara a versão instalada com um manifesto JSON local
(fornecido pelo usuário ou espelho) e, quando informado, confere o ``SHA-256``
do artefato baixado em modo *fail-closed*.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from pathlib import Path
from typing import Any

from . import __version__
from .statefile import JsonNestingError, loads_bounded_json

_HEX64 = re.compile(r"^[0-9a-f]{64}$")

#: A release manifest is a small JSON document (a version plus one
#: SHA-256 per artifact). Anything larger is not a manifest; the cap
#: keeps a hostile or mistaken file from being parsed whole.
MAX_MANIFEST_BYTES = 1 * 1024 * 1024


def parse_version(raw: str) -> tuple[int, ...]:
    """Converte string SemVer simples (ex.: ``'0.33.0'``) em tupla numérica."""
    if not isinstance(raw, str):
        raise ValueError(f"versão deve ser string, obtido {raw!r}")
    cleaned = raw.strip().lstrip("vV")
    parts = cleaned.split(".")
    if not parts or any(not p.isdigit() for p in parts):
        raise ValueError(f"versão inválida: {raw!r}")
    return tuple(int(p) for p in parts)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def check_release_manifest(
    manifest: dict[str, Any],
    *,
    installed_version: str = __version__,
    artifact_path: Path | None = None,
    artifact_name: str | None = None,
) -> dict[str, Any]:
    """Compara ``installed_version`` com ``manifest`` e valida SHA-256 se fornecido."""
    if not isinstance(manifest, dict):
        raise ValueError("manifesto deve ser um objeto dict")
    latest_raw = manifest.get("version")
    if not isinstance(latest_raw, str):
        raise ValueError("manifesto deve conter campo string 'version'")

    inst_tuple = parse_version(installed_version)
    latest_tuple = parse_version(latest_raw)
    update_available = latest_tuple > inst_tuple

    artifact_ok: bool | None = None
    expected_sha: str | None = None
    actual_sha: str | None = None
    if artifact_path is not None:
        p = Path(artifact_path)
        name = artifact_name or p.name
        artifacts = manifest.get("artifacts")
        if not isinstance(artifacts, dict) or name not in artifacts:
            raise ValueError(f"artefato {name!r} não declarado no manifesto")
        expected_sha = str(artifacts[name]).strip().lower()
        if not _HEX64.match(expected_sha):
            raise ValueError(f"SHA-256 inválido no manifesto para {name!r}")
        if not p.is_file():
            raise ValueError(f"arquivo não encontrado: {p}")
        actual_sha = sha256_file(p)
        artifact_ok = actual_sha == expected_sha

    return {
        "installed_version": installed_version,
        "manifest_version": latest_raw.strip().lstrip("vV"),
        "update_available": update_available,
        "artifact_checked": artifact_path is not None,
        "artifact_ok": artifact_ok,
        "expected_sha256": expected_sha,
        "actual_sha256": actual_sha,
        "note": (
            "Verificação 100% offline sobre manifesto local. Confere corrupção "
            "ou troca em trânsito; autenticidade do publicador exige assinatura "
            "independente."
        ),
    }


def load_manifest_file(path: Path) -> dict[str, Any]:
    """Load a local release manifest, fail-closed.

    The file must be a regular file (never a symlink, FIFO, or
    device), at most ``MAX_MANIFEST_BYTES``, valid UTF-8 JSON, and a
    JSON object at the top level. Every violation raises ValueError
    with a plain reason; nothing is followed or partially parsed.
    """
    p = Path(path)
    try:
        info = os.lstat(p)
    except OSError as error:
        raise ValueError(f"manifesto não encontrado: {p}") from error
    if stat.S_ISLNK(info.st_mode):
        raise ValueError(f"manifesto não pode ser um link simbólico: {p}")
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"manifesto deve ser um arquivo comum: {p}")
    if info.st_size > MAX_MANIFEST_BYTES:
        raise ValueError(
            f"manifesto excede o teto de {MAX_MANIFEST_BYTES} bytes: {p}")
    try:
        raw = p.read_bytes()
    except OSError as error:
        raise ValueError(f"manifesto ilegível: {p}: {error}") from error
    if len(raw) > MAX_MANIFEST_BYTES:  # grew between lstat and read
        raise ValueError(
            f"manifesto excede o teto de {MAX_MANIFEST_BYTES} bytes: {p}")
    try:
        # The bounded parser every other hostile-input importer
        # uses (hidden clients, 0.42.27, technical F2): a manifest
        # nested thousands of levels deep made the plain parser
        # die with a raw RecursionError traceback, while the same
        # file in import-catalog was refused in plain words.
        parsed = loads_bounded_json(raw)
    except JsonNestingError as error:
        raise ValueError(str(error)) from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"manifesto não é JSON UTF-8 válido: {error}") from error
    if not isinstance(parsed, dict):
        raise ValueError("manifesto deve ser um objeto JSON")
    return parsed
