"""Tests for signed thematic collection export/import."""

from __future__ import annotations

import json
import os

import pytest

from cypherlibrary.collections_export import (
    MAX_COLLECTION_BYTES,
    CollectionError,
    build_collection,
    collection_sha256,
    diff_with_shelf,
    export_collection_bytes,
    import_collection_bytes,
    read_collection_file,
    verify_collection,
    write_collection_file,
)
from cypherlibrary.identity import Identity


def _sample_items():
    return [
        {
            "work_id": "cl1-bbbb",
            "title": "Dom Casmurro",
            "author": "Machado de Assis",
            "year": 1899,
            "tags": ["brasil", "romance"],
        },
        {
            "work_id": "cl1-aaaa",
            "title": "Os Sertões",
            "author": "Euclides da Cunha",
            "year": 1902,
            "tags": ["brasil", "ensaio"],
        },
    ]


def test_roundtrip_is_deterministic_and_verifies():
    curator = Identity.from_seed(b"\x11" * 32)
    b1 = export_collection_bytes(
        curator,
        title="Clássicos Brasileiros",
        description="Seleção inicial em domínio público",
        items=_sample_items(),
        created_at="2026-12-19T00:00:00Z",
    )
    b2 = export_collection_bytes(
        curator,
        title="Clássicos Brasileiros",
        description="Seleção inicial em domínio público",
        items=list(reversed(_sample_items())),
        created_at="2026-12-19T00:00:00Z",
    )
    assert b1 == b2
    assert collection_sha256(b1) == collection_sha256(b2)

    verified = import_collection_bytes(b1)
    assert verified["pseudonym"] == curator.pseudonym
    assert [i["work_id"] for i in verified["payload"]["items"]] == [
        "cl1-aaaa",
        "cl1-bbbb",
    ]


def test_tampered_payload_or_pseudonym_is_refused():
    curator = Identity.from_seed(b"\x22" * 32)
    env = build_collection(
        curator,
        title="Filosofia",
        items=_sample_items(),
        created_at="2026-12-19T00:00:00Z",
    )
    tampered = json.loads(json.dumps(env))
    tampered["payload"]["title"] = "Adulterada"
    with pytest.raises(CollectionError):
        verify_collection(tampered)

    wrong_pseudo = json.loads(json.dumps(env))
    wrong_pseudo["pseudonym"] = "curator-000000000000"
    with pytest.raises(CollectionError):
        verify_collection(wrong_pseudo)


def test_duplicate_work_id_and_oversized_payload_refused():
    curator = Identity.from_seed(b"\x33" * 32)
    dup = [
        {"work_id": "cl1-same", "title": "A"},
        {"work_id": "cl1-same", "title": "B"},
    ]
    with pytest.raises(CollectionError):
        build_collection(curator, title="Dup", items=dup)

    with pytest.raises(CollectionError):
        import_collection_bytes(b" " * (MAX_COLLECTION_BYTES + 1))


def test_file_roundtrip_symlink_refusal_and_diff(tmp_path):
    curator = Identity.from_seed(b"\x44" * 32)
    raw = export_collection_bytes(
        curator,
        title="Direito",
        items=_sample_items(),
        created_at="2026-12-19T00:00:00Z",
    )
    path = tmp_path / "direito.collection.json"
    digest = write_collection_file(path, raw)
    assert digest == collection_sha256(raw)

    loaded = read_collection_file(path)
    assert diff_with_shelf(loaded, {"cl1-aaaa", "cl1-other"}) == {
        "present": ["cl1-aaaa"],
        "missing": ["cl1-bbbb"],
    }

    link = tmp_path / "link.collection.json"
    os.symlink(path, link)
    with pytest.raises(CollectionError):
        read_collection_file(link)
