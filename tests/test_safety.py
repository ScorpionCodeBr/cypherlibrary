"""Tests for LIV anti-spam quotas and unwanted/illegal content safety."""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.safety import (
    CONTENT_DENYLIST_FILE,
    AdmissionLedger,
    AdmissionPolicy,
    ContentDenylist,
    ContentFilter,
    SafetyError,
)


def test_admission_ledger_enforces_hourly_daily_and_sybil_budgets(tmp_path):
    now = [1_700_000_000.0]
    policy = AdmissionPolicy(
        max_records_per_curator_per_hour=2,
        max_records_per_curator_per_day=3,
        max_new_curators_per_day=2,
        exempt_curators=frozenset({"exempt_key"}),
    )
    ledger = AdmissionLedger(policy=policy, path=tmp_path, clock=lambda: now[0])

    # Exempt curator is never throttled.
    for _ in range(5):
        assert ledger.admit("exempt_key") == (True, "exempt")

    # Curator A: 2 per hour allowed, 3rd refused.
    assert ledger.admit("cur_a") == (True, "ok")
    assert ledger.admit("cur_a") == (True, "ok")
    assert ledger.admit("cur_a") == (False, "hourly_quota")

    # Advance 61 minutes: 3rd record in same day allowed, 4th hits daily cap.
    now[0] += 3660.0
    assert ledger.admit("cur_a") == (True, "ok")
    assert ledger.admit("cur_a") == (False, "daily_quota")

    # Sybil budget: cur_b is 2nd new curator today (allowed), cur_c is 3rd (refused).
    assert ledger.admit("cur_b") == (True, "ok")
    assert ledger.admit("cur_c") == (False, "new_curator_budget")

    # Persists across reload.
    reloaded = AdmissionLedger(policy=policy, path=tmp_path, clock=lambda: now[0])
    assert reloaded.admit("cur_c") == (False, "new_curator_budget")


def test_content_denylist_is_fail_closed_and_supports_bundle_exchange(tmp_path):
    src_dir = tmp_path / "src"
    dst_dir = tmp_path / "dst"
    wid = "cl1-" + "a" * 64

    src = ContentDenylist(src_dir)
    assert src.deny(wid, reason="illegal", note="confirmed hash")
    assert src.is_denied(wid)
    assert src.reason_for(wid) == "illegal"

    # Export and import into another volunteer shelf.
    bundle = src.export_bundle()
    dst = ContentDenylist(dst_dir)
    assert dst.import_bundle(bundle) == 1
    assert dst.is_denied(wid)
    # Re-importing same bundle is idempotent.
    assert dst.import_bundle(bundle) == 0

    # Fail closed on corruption.
    (dst_dir / CONTENT_DENYLIST_FILE).write_text("{corrupt", encoding="utf-8")
    with pytest.raises(SafetyError):
        ContentDenylist(dst_dir)


def test_node_ban_content_purges_and_blocks_resync(tmp_path):
    peer = Node(path=tmp_path / "peer", name="peer")
    shelf = Node(path=tmp_path / "shelf", name="shelf")
    curator = Identity.generate()
    rec = peer.add_work(
        b"Conteudo ilegal de teste.\n", curator,
        title="Obra Proibida", author="Alguem", format="txt",
        license="Public domain")

    shelf.sync_from(peer)
    assert shelf.has_work(rec.work_id)
    assert rec.record_id in shelf.records

    # Ban locally: purges bytes, manifest, records, and refuses re-sync.
    report = shelf.ban_content(rec.work_id, reason="illegal", note="test ban")
    assert report["newly_banned"] is True
    assert report["records_removed"] == 1
    assert not shelf.has_work(rec.work_id)
    assert rec.record_id not in shelf.records

    sync_report = shelf.sync_from(peer)
    assert sync_report["rejected"] >= 1
    assert not shelf.has_work(rec.work_id)
    assert rec.record_id not in shelf.records

    # Persists across Node restart.
    reopened = Node(path=tmp_path / "shelf", name="shelf")
    assert reopened.content_denylist.is_denied(rec.work_id)
    reopened.sync_from(peer)
    assert not reopened.has_work(rec.work_id)


def test_node_content_filter_and_antispam_during_sync(tmp_path):
    peer = Node(path=tmp_path / "peer", name="peer")
    shelf = Node(path=tmp_path / "shelf", name="shelf")
    spammer = Identity.generate()

    good = peer.add_work(
        b"Livro bom 1.\n", spammer, title="Dom Casmurro",
        author="Machado", format="txt", license="Public domain",
        tags=["classico"])
    unwanted = peer.add_work(
        b"Conteudo indesejado.\n", spammer, title="Promoção Cassino",
        author="Bot", format="txt", license="Public domain",
        tags=["spam-tag"])
    flood = peer.add_work(
        b"Livro bom 2.\n", spammer, title="Quincas Borba",
        author="Machado", format="txt", license="Public domain",
        tags=["classico"])

    # Block unwanted tag/term and cap curator to 1 record/hour.
    shelf.set_content_filter(ContentFilter(
        blocked_tags=frozenset({"spam-tag"}),
        blocked_terms=frozenset({"promocao cassino"}),
    ))
    shelf.set_admission_policy(AdmissionPolicy(
        max_records_per_curator_per_hour=1,
        max_records_per_curator_per_day=5,
        max_new_curators_per_day=10,
    ))

    report = shelf.sync_from(peer)
    assert report["records"] == 1
    assert report["rejected"] >= 2
    assert unwanted.record_id not in shelf.records
    assert len(shelf.records) == 1
    assert (good.record_id in shelf.records) ^ (flood.record_id in shelf.records)
