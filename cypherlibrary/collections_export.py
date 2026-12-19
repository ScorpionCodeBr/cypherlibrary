"""Signed thematic collections for offline shelf sharing.

Exports and verifies curated lists of works ("shelves" such as Brazilian
classics, law, or philosophy) as deterministic JSON envelopes signed with
a curator's local Ed25519 :class:`~cypherlibrary.identity.Identity`.

No central server is required: a reader can receive a ``.collection.json``
file offline, verify the curator's signature locally, and compare the
listed ``work_id`` values against their own shelf with
:func:`diff_with_shelf`.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path
from typing import Any

from .identity import Identity, pseudonym_for, verify_signature

SCHEMA = "cypherlibrary-collection-v1"
DOMAIN_PREFIX = b"cypherlibrary-collection-v1\n"

MAX_COLLECTION_BYTES = 1_048_576
MAX_COLLECTION_ITEMS = 5_000
MAX_TITLE_LEN = 200
MAX_DESCRIPTION_LEN = 2_000
MAX_ITEM_TEXT_LEN = 300
MAX_TAG_LEN = 64
MAX_TAGS_PER_ITEM = 20


class CollectionError(ValueError):
    """Raised when a collection file or payload fails validation."""


def _canonical_bytes(payload: dict[str, Any]) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _clean_text(value: Any, *, field: str, max_len: int, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise CollectionError(f"{field} deve ser texto")
    text = value.strip()
    if not allow_empty and not text:
        raise CollectionError(f"{field} não pode ficar vazio")
    if len(text) > max_len:
        raise CollectionError(f"{field} excede o limite de {max_len} caracteres")
    if any(ord(ch) < 32 and ch not in ("\n", "\t") for ch in text):
        raise CollectionError(f"{field} contém caracteres de controle inválidos")
    return text


def _normalize_item(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise CollectionError("cada item da coleção deve ser um objeto JSON")
    work_id = _clean_text(raw.get("work_id"), field="work_id", max_len=128)
    item: dict[str, Any] = {"work_id": work_id}

    if "title" in raw and raw["title"] is not None:
        item["title"] = _clean_text(raw["title"], field="title", max_len=MAX_ITEM_TEXT_LEN)
    if "author" in raw and raw["author"] is not None:
        item["author"] = _clean_text(
            raw["author"], field="author", max_len=MAX_ITEM_TEXT_LEN, allow_empty=True
        )
    if "year" in raw and raw["year"] is not None:
        year = raw["year"]
        if isinstance(year, bool) or not isinstance(year, int):
            raise CollectionError("year deve ser um número inteiro")
        item["year"] = year
    if "tags" in raw and raw["tags"] is not None:
        tags = raw["tags"]
        if not isinstance(tags, list) or len(tags) > MAX_TAGS_PER_ITEM:
            raise CollectionError(f"tags deve ser uma lista com até {MAX_TAGS_PER_ITEM} itens")
        cleaned_tags = sorted(
            {_clean_text(tag, field="tag", max_len=MAX_TAG_LEN) for tag in tags}
        )
        item["tags"] = cleaned_tags
    return item


def _normalize_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise CollectionError("payload da coleção deve ser um objeto JSON")
    if payload.get("schema") != SCHEMA:
        raise CollectionError(f"schema inválido: esperado {SCHEMA!r}")

    title = _clean_text(payload.get("title"), field="title", max_len=MAX_TITLE_LEN)
    description = _clean_text(
        payload.get("description", ""),
        field="description",
        max_len=MAX_DESCRIPTION_LEN,
        allow_empty=True,
    )
    language = _clean_text(
        payload.get("language", "pt"), field="language", max_len=32
    ).lower()
    created_at = _clean_text(payload.get("created_at"), field="created_at", max_len=64)

    curator = payload.get("curator")
    if not isinstance(curator, str) or len(curator) != 64:
        raise CollectionError("curator deve ser a chave pública Ed25519 em hex (64 chars)")
    try:
        bytes.fromhex(curator)
    except ValueError as exc:
        raise CollectionError("curator contém hexadecimal inválido") from exc
    curator = curator.lower()

    raw_items = payload.get("items")
    if not isinstance(raw_items, list):
        raise CollectionError("items deve ser uma lista")
    if len(raw_items) > MAX_COLLECTION_ITEMS:
        raise CollectionError(f"coleção excede o limite de {MAX_COLLECTION_ITEMS} obras")

    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    for raw_item in raw_items:
        item = _normalize_item(raw_item)
        if item["work_id"] in seen:
            raise CollectionError(f"work_id duplicado na coleção: {item['work_id']}")
        seen.add(item["work_id"])
        items.append(item)
    items.sort(key=lambda entry: entry["work_id"])

    return {
        "schema": SCHEMA,
        "title": title,
        "description": description,
        "language": language,
        "created_at": created_at,
        "curator": curator,
        "items": items,
    }


def _signing_message(payload: dict[str, Any]) -> bytes:
    return DOMAIN_PREFIX + _canonical_bytes(payload)


def collection_sha256(data: bytes) -> str:
    """Return the lowercase SHA-256 hex digest of raw collection bytes."""
    return hashlib.sha256(data).hexdigest()


def build_collection(
    identity: Identity,
    *,
    title: str,
    items: list[dict[str, Any]],
    description: str = "",
    language: str = "pt",
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build and sign a deterministic thematic collection envelope."""
    timestamp = created_at or _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = _normalize_payload(
        {
            "schema": SCHEMA,
            "title": title,
            "description": description,
            "language": language,
            "created_at": timestamp,
            "curator": identity.public_key_hex,
            "items": items,
        }
    )
    signature = identity.sign(_signing_message(payload)).hex()
    return {
        "payload": payload,
        "pseudonym": pseudonym_for(payload["curator"]),
        "signature": signature,
    }


def verify_collection(envelope: Any) -> dict[str, Any]:
    """Validate structure and Ed25519 signature of a collection envelope.

    Returns the normalized payload dictionary (with ``pseudonym`` added
    in a shallow copy) on success; raises :class:`CollectionError` otherwise.
    """
    if not isinstance(envelope, dict):
        raise CollectionError("envelope da coleção deve ser um objeto JSON")
    payload = _normalize_payload(envelope.get("payload"))

    sig_hex = envelope.get("signature")
    if not isinstance(sig_hex, str) or len(sig_hex) != 128:
        raise CollectionError("signature deve ser uma assinatura Ed25519 em hex (128 chars)")
    try:
        sig_bytes = bytes.fromhex(sig_hex)
    except ValueError as exc:
        raise CollectionError("signature contém hexadecimal inválido") from exc

    if not verify_signature(payload["curator"], _signing_message(payload), sig_bytes):
        raise CollectionError("assinatura Ed25519 inválida ou coleção adulterada")

    expected_pseudonym = pseudonym_for(payload["curator"])
    declared = envelope.get("pseudonym")
    if declared is not None and declared != expected_pseudonym:
        raise CollectionError("pseudonym não corresponde à chave pública do curador")

    return {
        "payload": payload,
        "pseudonym": expected_pseudonym,
        "signature": sig_hex.lower(),
    }


def export_collection_bytes(
    identity: Identity,
    *,
    title: str,
    items: list[dict[str, Any]],
    description: str = "",
    language: str = "pt",
    created_at: str | None = None,
) -> bytes:
    """Serialize a signed collection to deterministic UTF-8 JSON bytes."""
    envelope = build_collection(
        identity,
        title=title,
        items=items,
        description=description,
        language=language,
        created_at=created_at,
    )
    data = (json.dumps(envelope, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode(
        "utf-8"
    )
    if len(data) > MAX_COLLECTION_BYTES:
        raise CollectionError(f"coleção serializada excede {MAX_COLLECTION_BYTES} bytes")
    return data


def import_collection_bytes(data: bytes) -> dict[str, Any]:
    """Parse and cryptographically verify a collection from raw JSON bytes."""
    if not isinstance(data, (bytes, bytearray)):
        raise CollectionError("dados da coleção devem ser bytes")
    if len(data) > MAX_COLLECTION_BYTES:
        raise CollectionError(f"coleção excede o limite de {MAX_COLLECTION_BYTES} bytes")
    try:
        decoded = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CollectionError(f"JSON inválido na coleção: {exc}") from exc
    return verify_collection(decoded)


def read_collection_file(path: str | Path) -> dict[str, Any]:
    """Safely read and verify a collection file (refuses symlinks and oversized files)."""
    target = Path(path)
    try:
        st = os.lstat(target)
    except OSError as exc:
        raise CollectionError(f"não foi possível acessar o arquivo: {exc}") from exc
    if stat.S_ISLNK(st.st_mode):
        raise CollectionError("symlinks não são aceitos como arquivo de coleção")
    if not stat.S_ISREG(st.st_mode):
        raise CollectionError("caminho da coleção não é um arquivo regular")
    if st.st_size > MAX_COLLECTION_BYTES:
        raise CollectionError(f"arquivo excede o limite de {MAX_COLLECTION_BYTES} bytes")
    return import_collection_bytes(target.read_bytes())


def write_collection_file(path: str | Path, data: bytes) -> str:
    """Atomically write verified collection bytes and return their SHA-256 hex."""
    import_collection_bytes(data)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".collection-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return collection_sha256(data)


def diff_with_shelf(verified: dict[str, Any], known_work_ids: set[str] | list[str]) -> dict[str, list[str]]:
    """Compare a verified collection's work IDs against a local shelf."""
    known = set(known_work_ids)
    wanted = [item["work_id"] for item in verified["payload"]["items"]]
    present = [wid for wid in wanted if wid in known]
    missing = [wid for wid in wanted if wid not in known]
    return {"present": present, "missing": missing}
