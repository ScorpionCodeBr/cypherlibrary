"""Signature-verification budget: intake bounds storage, this bounds work.

Reproduced first, measured 2026-12-18 on the standard-library
Ed25519 path (the single-file archive and the installed app): one
verification costs about 6.6 ms of CPU, valid or forged; 200 forged
records in a bundle cost 1.278 s of CPU and admitted nothing; a
well-formed forged record is 725 bytes, so a 64 MiB bundle carries
about 92,000 of them -- roughly ten minutes of CPU in one import,
because every intake budget is consulted only about material that
already verified. Sync had the same hole at the same caps, plus a
thousand gossip announcements per peer behind it.

Now one import, one sync round, and one automatic network round each
share a single declared verification budget across every signed
section, statements first. These tests count ``verify()`` calls
instead of watching a clock: the count is the work, on any machine.
Excess is deferred unverified -- never stored, never fetched for,
never counted rejected -- and repeating the operation admits the
next slice, because what landed is an exact duplicate and costs
nothing to recognise.
"""

import dataclasses
import json
import time

import pytest

from cypherlibrary import (
    Identity, Node, announce, export_bundle, import_bundle)
from cypherlibrary.bundle import (
    BUNDLE_FORMAT,
    DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_IMPORT,
    BundleError,
)
from cypherlibrary.catalog import CatalogRecord, Collection
from cypherlibrary.cli import _print_deferred_hint, _print_import_deferred_hint
from cypherlibrary.cli import main as cli_main
from cypherlibrary.holders import HolderStatement
from cypherlibrary.keystatements import KeyStatement, revoke_statement
from cypherlibrary.network import (
    ROUND_MAX_SIGNATURE_VERIFICATIONS,
    NetworkService,
    NetworkSettings,
)
from cypherlibrary.node import DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_SYNC
from cypherlibrary.notes import SignedNote
from cypherlibrary.peers import PeerAnnouncement

SIGNED = (CatalogRecord, Collection, KeyStatement, SignedNote,
          PeerAnnouncement, HolderStatement)


@pytest.fixture
def verify_counter(monkeypatch):
    counts = {cls.__name__: 0 for cls in SIGNED}
    for cls in SIGNED:
        original = cls.verify

        def counting(self, _cls=cls, _original=original):
            counts[_cls.__name__] += 1
            return _original(self)

        monkeypatch.setattr(cls, "verify", counting)
    counts["total"] = lambda: sum(
        value for value in counts.values() if isinstance(value, int))
    return counts


def add_works(node, identity, count, prefix="Work"):
    return [
        node.add_work(f"{prefix} {i} ".encode() * 10, identity,
                      title=f"{prefix} {i}", format="txt", chunk_size=128)
        for i in range(count)
    ]


def origin_with(count, prefix="Work"):
    origin = Node("origin")
    identity = Identity.generate()
    records = add_works(origin, identity, count, prefix)
    return origin, identity, records


def payload_of(bundle):
    return json.loads(bundle)


def bundle_of(payload):
    return json.dumps(payload).encode("utf-8")


def forged_records(record, count):
    entry = record.to_dict()
    return [dict(entry, title=f"Forged {i}") for i in range(count)]


def state_of(node):
    return (dict(node.records), dict(node.collections), dict(node.notes),
            dict(node.pending), dict(node.manifests), dict(node.peers),
            dict(node.key_statements), dict(node.holder_statements))


def test_defaults_mirror_across_import_sync_and_round():
    # One file may not make this shelf work harder than one sync
    # round may, and the automatic round is not a side door.
    assert DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_IMPORT == \
        DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_SYNC
    assert ROUND_MAX_SIGNATURE_VERIFICATIONS == \
        DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_SYNC
    # Sized against the real signed shelf of about fifty works, not
    # the section caps: generous, and still two orders of magnitude
    # under a bundle at the caps.
    assert 1_000 <= DEFAULT_MAX_SIGNATURE_VERIFICATIONS_PER_IMPORT <= 5_000


def test_hostile_bundle_spends_the_budget_and_no_more(verify_counter):
    origin, _, records = origin_with(1)
    payload = {"format": BUNDLE_FORMAT, "exported_at": int(time.time()),
               "records": forged_records(records[0], 60),
               "manifests": [m.to_dict()
                             for m in origin.manifests.values()]}
    shelf = Node("shelf")
    report = import_bundle(shelf, bundle_of(payload),
                           max_signature_verifications=10)
    assert verify_counter["total"]() == 10
    assert report["signature_verifications"] == 10
    assert report["rejected"] == 10        # judged, and forged
    assert report["deferred_verification_items"] == 50  # never judged
    assert report["records"] == 0 and not shelf.records
    # The manifest is vouched for by nothing verified here, so it is
    # not kept; its record was deferred, so it counts deferred.
    assert report["manifests"] == 0 and not shelf.pending
    assert report["deferred_manifests"] == 1


def test_legitimate_bundle_arrives_in_slices_and_ends_identical():
    origin, identity, records = origin_with(7)
    origin.publish_collection(
        identity, "Shelf", [r.work_id for r in records])
    origin.add_peer_announcement(announce(
        Identity.generate(), "shelf-a", ["http://203.0.113.10:8788"]))
    bundle = export_bundle(origin)

    whole = Node("whole")
    import_bundle(whole, bundle, max_signature_verifications=None)

    sliced = Node("sliced")
    reports = []
    for _ in range(10):
        report = import_bundle(sliced, bundle,
                               max_signature_verifications=3)
        reports.append(report)
        if not report["deferred_verification_items"]:
            break
    assert reports[0]["deferred_verification_items"] > 0
    assert reports[-1]["deferred_verification_items"] == 0
    # Every slice made progress: what landed became an exact
    # duplicate, so no slice re-spent the budget on it.
    assert all(r["signature_verifications"] <= 3 for r in reports)
    assert state_of(sliced) == state_of(whole)


def test_budget_that_covers_the_file_changes_nothing():
    # Equivalence: a mixed file -- valid, forged, malformed,
    # collection, announcement -- under a covering budget produces
    # the identical report and state as no budget at all.
    origin, identity, records = origin_with(4)
    origin.publish_collection(
        identity, "Shelf", [r.work_id for r in records])
    origin.add_peer_announcement(announce(
        Identity.generate(), "shelf-a", ["http://203.0.113.10:8788"]))
    payload = payload_of(export_bundle(origin))
    payload["records"] += forged_records(records[0], 3)
    payload["records"] += [{"title": "malformed"}, "not an object"]
    bundle = bundle_of(payload)

    results = []
    for budget in (None, 10_000):
        shelf = Node("shelf")
        report = import_bundle(shelf, bundle,
                               max_signature_verifications=budget)
        results.append((report, state_of(shelf)))
    assert results[0] == results[1]
    assert results[0][0]["deferred_verification_items"] == 0
    assert results[0][0]["rejected"] == 5


def test_cheap_refusals_and_duplicates_spend_nothing(verify_counter):
    origin, identity, records = origin_with(2)
    shelf = Node("shelf")
    import_bundle(shelf, export_bundle(origin),
                  max_signature_verifications=1)
    held = list(shelf.records.values())
    assert len(held) == 1

    # Blocked forgeries, malformed entries, and the exact duplicate
    # stand in front of the one new valid record; a budget of one
    # still reaches it.
    blocked_origin, blocked_identity, blocked = origin_with(1, "Blocked")
    shelf.trust_list.block(blocked_identity.public_key_hex)
    payload = payload_of(export_bundle(origin))
    payload["records"] = (
        forged_records(blocked[0], 20)
        + [{"title": "malformed"}] * 5
        + payload["records"])
    before = verify_counter["total"]()
    report = import_bundle(shelf, bundle_of(payload),
                           max_signature_verifications=1)
    assert report["records"] == 1
    assert report["deferred_verification_items"] == 0
    assert verify_counter["total"]() - before == 1
    assert len(shelf.records) == 2


def test_statement_flood_never_admits_the_records_behind_it():
    # Statements spend first on purpose: if a flood of forged
    # statements exhausts the budget, the records behind it -- here
    # signed by a key the real revocation in the same file kills --
    # are deferred too, never admitted verified.
    origin, identity, records = origin_with(3)
    revocation = revoke_statement(identity, issued_at=int(time.time()))
    strangers = []
    for i in range(6):
        other = Identity.generate()
        statement = revoke_statement(other, issued_at=int(time.time()))
        entry = statement.to_dict()
        entry["reason"] = f"forged {i}"   # signature no longer matches
        strangers.append(entry)
    payload = payload_of(export_bundle(origin))
    payload["key_statements"] = strangers + [revocation.to_dict()]

    shelf = Node("shelf")
    report = import_bundle(shelf, bundle_of(payload),
                           max_signature_verifications=4)
    assert report["signature_verifications"] == 4
    assert report["records"] == 0 and not shelf.records
    assert report["deferred_verification_items"] >= 3

    # With room to judge it, the revocation lands and its key's
    # records are refused cheaply, before the budget is asked.
    shelf = Node("shelf")
    payload["key_statements"] = [revocation.to_dict()]
    report = import_bundle(shelf, bundle_of(payload),
                           max_signature_verifications=1)
    assert report["key_statements"] == 1
    assert report["records"] == 0 and not shelf.records
    assert report["deferred_verification_items"] == 0


def test_zero_budget_verifies_nothing_new_and_bad_budgets_refuse():
    origin, _, _ = origin_with(3)
    bundle = export_bundle(origin)
    shelf = Node("shelf")
    report = import_bundle(shelf, bundle, max_signature_verifications=0)
    assert report["signature_verifications"] == 0
    assert report["deferred_verification_items"] == 3
    assert report["rejected"] == 0 and not shelf.records
    for bad in (-1, True, "many", 1.5):
        with pytest.raises(BundleError):
            import_bundle(Node("s"), bundle,
                          max_signature_verifications=bad)
        with pytest.raises(ValueError):
            Node("s", max_signature_verifications_per_sync=bad)


def test_sync_hostile_catalog_is_bounded_and_never_wanted(verify_counter):
    origin, _, records = origin_with(1)
    for i in range(40):
        forged = dataclasses.replace(records[0], title=f"Forged {i}")
        origin.records[forged.record_id] = forged
    shelf = Node("shelf", max_signature_verifications_per_sync=6)
    report = shelf.sync_from(origin)
    assert verify_counter["total"]() <= 6
    assert report["signature_verifications"] == 6
    assert report["deferred_verification_items"] > 0
    # Nothing unverified was stored, wanted, fetched, or pinned:
    # only what verified inside the budget can be here.
    assert all(r.verify() for r in shelf.records.values())
    assert set(shelf.pending) <= {records[0].work_id}
    assert set(shelf.pinned) <= {records[0].work_id}


def test_sync_legitimate_catalog_continues_in_slices():
    origin, identity, records = origin_with(6)
    origin.publish_collection(
        identity, "Shelf", [r.work_id for r in records])
    whole = Node("whole")
    whole.sync_from(origin, budgets={"max_signature_verifications": None})

    sliced = Node("sliced")
    for _ in range(12):
        report = sliced.sync_from(
            origin, budgets={"max_signature_verifications": 2})
        assert report["signature_verifications"] <= 2
        if not report["deferred_verification_items"]:
            break
    assert report["deferred_verification_items"] == 0
    assert dict(sliced.records) == dict(whole.records)
    assert dict(sliced.collections) == dict(whole.collections)
    assert sliced.pinned == whole.pinned
    assert all(sliced.has_work(r.work_id) for r in records)


def test_gossip_spends_what_the_catalog_left(verify_counter):
    origin, _, records = origin_with(5)
    for i in range(4):
        origin.add_peer_announcement(announce(
            Identity.generate(), f"shelf-{i}",
            [f"http://203.0.113.{10 + i}:8788"]))
    shelf = Node("shelf")
    report = shelf.sync_from(
        origin, budgets={"max_signature_verifications": 5})
    # The catalog spent the whole allowance; announcements behind it
    # are deferred, not a second budget.
    assert report["signature_verifications"] == 5
    assert report["peers"] == 0 and not shelf.peers
    assert report["deferred_verification_items"] == 4
    # The next round recognises the catalog for free and learns them.
    report = shelf.sync_from(
        origin, budgets={"max_signature_verifications": 5})
    assert report["peers"] == 4
    assert report["deferred_verification_items"] == 0


def test_automatic_round_spends_one_budget_across_batches(tmp_path):
    node = Node("b", path=tmp_path / "b")
    settings = NetworkSettings(
        entry_points=[], try_port_mapping=False,
        sync_interval_seconds=3600)
    service = NetworkService(
        node, settings=settings, allow_port_mapping=False)
    service.settings.manual_peers = [
        f"http://203.0.113.{index}:8788" for index in range(1, 9)]
    seen = []

    def fake_sync(urls, timeout=None, fetch_accept=None, budgets=None,
                  confirmed_non_book_works=()):
        seen.append(budgets["max_signature_verifications"])
        return {"peers_failed": 0, "records": 0, "works": 0,
                "fetched_bytes": 0,
                "deferred_new_curator_items": 0,
                "deferred_curator_items": 0,
                "signature_verifications":
                    budgets["max_signature_verifications"],
                "deferred_verification_items": 7}

    node.sync_from_urls = fake_sync
    service.settings.enabled = True
    service.running = True
    report = service._sync_round()
    assert seen == [ROUND_MAX_SIGNATURE_VERIFICATIONS, 0]
    assert report["deferred_verification_items"] == 14


def test_hints_name_the_deferral_and_the_way_forward(capsys):
    _print_import_deferred_hint({"deferred_verification_items": 50})
    _print_deferred_hint({"deferred_verification_items": 50})
    out = capsys.readouterr().out
    assert "50 signed entr(ies) in this file were deferred" in out
    assert "its signature was not judged" in out
    assert "--max-signature-verifications on import-catalog" in out
    assert "--max-signature-verifications-per-sync" in out
    assert "trust block" in out


def test_cli_import_budget_flag(tmp_path, capsys):
    origin, _, _ = origin_with(5)
    bundle = tmp_path / "bundle.json"
    bundle.write_bytes(export_bundle(origin))
    data = str(tmp_path / "shelf")
    assert cli_main(["--data", data, "import-catalog", str(bundle),
                     "--max-signature-verifications", "2"]) == 0
    out = capsys.readouterr().out
    assert "'deferred_verification_items': 3" in out
    assert "deferred by the signature-verification budget" in out
    # Again, and again: the same file admits the next slice.
    assert cli_main(["--data", data, "import-catalog", str(bundle),
                     "--max-signature-verifications", "2"]) == 0
    assert cli_main(["--data", data, "import-catalog", str(bundle),
                     "--max-signature-verifications", "2"]) == 0
    out = capsys.readouterr().out
    assert "'deferred_verification_items': 0" in out
    assert cli_main(["--data", data, "import-catalog", str(bundle),
                     "--max-signature-verifications", "-2"]) == 1
