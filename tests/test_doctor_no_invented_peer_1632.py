"""Doctor never invents a peer (hidden clients, 2026-12-18 15:22).

Reproduced before the fix on a synthetic shelf with ``peers.json``
empty, the network off by default and no living volunteer network
in existence: a corrupt own book and a malformed catalog entry
were both answered, in English first, with "sync from a peer that
holds the work ... if no peer has it, this copy is lost" -- advice
nobody could follow, over paths the software really offers (a
bundled book's record page, the original file added again, a
safety copy). Now a peer is mentioned only when this shelf can
name one from its own state: a fresh, verified announcement (its
own excluded), and for a work only when that key freshly claims
to hold it -- still never as proof anyone is online now. The
report answers in plain Portuguese first, English detail after,
the convention restoring adopted. Repair's remedies follow the
same license.
"""

import json
import time

from cypherlibrary import Identity, Node
from cypherlibrary.cli import main
from cypherlibrary.doctor import audit_shelf, format_report
from cypherlibrary.holders import HolderStatement
from cypherlibrary.identity import load_or_create_identity_file
from cypherlibrary.peers import PeerAnnouncement
from cypherlibrary.repair import format_repair_report, repair_shelf

NOW = int(time.time())


def make_shelf(tmp_path, data=b"livro proprio sintetico\n" * 50,
               title="Livro Proprio 1632"):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    record = node.add_work(data, Identity.generate(), title=title)
    return shelf, record


def damage(shelf):
    chunk = next((shelf / "chunks").iterdir())
    data = bytearray(chunk.read_bytes())
    data[0] ^= 0xFF
    chunk.write_bytes(bytes(data))


def announce(shelf, identity, work_id=None, *, fresh=True,
             name="prateleira-vizinha"):
    peer = PeerAnnouncement(
        name=name, addresses=["http://203.0.113.10:8788"],
        created_at=NOW - 60 if fresh else NOW - 10_000,
        expires_at=NOW + 3600 if fresh else NOW - 5_000,
    ).sign_with(identity)
    (shelf / "peers.json").write_text(json.dumps([peer.to_dict()]))
    if work_id:
        claim = HolderStatement(
            work_ids=[work_id], created_at=NOW - 60,
            expires_at=NOW + 3600).sign_with(identity)
        (shelf / "holder_statements.json").write_text(
            json.dumps([claim.to_dict()]))


def work_finding(report):
    return next(f for f in report.problems if f.check == "works")


def test_no_peers_never_suggests_one_and_speaks_portuguese_first(
        tmp_path, capsys):
    shelf, _ = make_shelf(tmp_path)
    damage(shelf)
    records = json.loads((shelf / "records.json").read_text())
    records.append({"bogus": 1})
    (shelf / "records.json").write_text(json.dumps(records))
    assert json.loads((shelf / "peers.json").read_text()) == []

    report = audit_shelf(shelf)
    out = format_report(report)
    assert report.exit_code == 1
    assert "sync from a peer" not in out
    assert "sync-known" not in out
    assert "this copy is lost" not in out
    # Portuguese first, real paths named, English detail after.
    assert out.startswith("Conferência da prateleira")
    assert out.index("O que fazer:") < out.index("Detalhe técnico")
    assert "não conhece nenhuma outra prateleira" in out
    assert "arquivo original" in out and "adicione ele de novo" in out
    assert "cópia de segurança" in out
    assert "não se mistura nesta prateleira" in out  # restore truth
    assert "Código de saída 1" in out
    finding = work_finding(report)
    assert finding.suggestion_pt.startswith("“Livro Proprio 1632”")
    assert report.to_dict()["findings"][-1]["suggestion_pt"]
    assert main(["--data", str(shelf), "doctor"]) == 1
    assert "sync from a peer" not in capsys.readouterr().out


def test_bundled_book_returns_from_its_record_page(tmp_path):
    from cypherlibrary.starter import STARTER_WORKS
    bundled = STARTER_WORKS[0]
    shelf, record = make_shelf(tmp_path, bundled.data, bundled.title)
    assert record.work_id == bundled.work_id
    damage(shelf)
    report = audit_shelf(shelf)
    finding = work_finding(report)
    assert "record page" in finding.suggestion
    assert "ficha dele no LIV" in finding.suggestion_pt
    assert "sem rede" in finding.suggestion_pt
    assert "peer" not in finding.suggestion


def test_known_fresh_holder_may_be_named_precisely(tmp_path):
    shelf, record = make_shelf(tmp_path)
    damage(shelf)
    announce(shelf, Identity.generate(), record.work_id)
    report = audit_shelf(shelf)
    finding = work_finding(report)
    assert "prateleira-vizinha" in finding.suggestion
    assert "sync-known" in finding.suggestion
    assert "does not prove" in finding.suggestion
    assert "não prova que aquela prateleira esteja no ar" \
        in finding.suggestion_pt
    # The real local paths still come first, not the network.
    assert finding.suggestion.index("original file") < \
        finding.suggestion.index("sync-known")
    assert report.summary["known_shelves_fresh"] == 1


def test_fresh_peer_without_a_claim_is_no_source_for_the_work(tmp_path):
    shelf, _ = make_shelf(tmp_path)
    damage(shelf)
    announce(shelf, Identity.generate())  # announcement, no claim
    report = audit_shelf(shelf)
    assert "sync-known" not in work_finding(report).suggestion
    assert "anúncio recente de 1 outra" in format_report(report)


def test_expired_and_own_announcements_name_nobody(tmp_path):
    shelf, record = make_shelf(tmp_path)
    damage(shelf)
    announce(shelf, Identity.generate(), record.work_id, fresh=False)
    report = audit_shelf(shelf)
    assert "sync-known" not in format_report(report)
    assert report.summary["known_shelves_fresh"] == 0

    own, _ = load_or_create_identity_file(shelf / "node.key")
    announce(shelf, own, record.work_id, name="eu-mesma")
    report = audit_shelf(shelf)
    assert "sync-known" not in format_report(report)
    assert report.summary["known_shelves_fresh"] == 0


def test_healthy_and_missing_shelves_answer_in_portuguese(tmp_path):
    shelf, _ = make_shelf(tmp_path)
    report = audit_shelf(shelf)
    out = format_report(report)
    assert report.exit_code == 0
    assert out.startswith("Conferência da prateleira")
    assert "Tudo certo" in out and "OK:" in out
    missing = audit_shelf(tmp_path / "nada")
    assert missing.exit_code == 1
    assert "não há prateleira nesta pasta" in format_report(missing)


def test_repair_remedies_follow_the_same_license(tmp_path):
    shelf, record = make_shelf(tmp_path)
    damage(shelf)
    report = repair_shelf(shelf)
    out = format_repair_report(report)
    assert "sync from a peer" not in out
    assert "sync any work" not in out
    assert "sync-known" not in out
    assert "original file" in out and "safety copy" in out

    announce(shelf, Identity.generate(), record.work_id)
    out = format_repair_report(repair_shelf(shelf))
    assert "prateleira-vizinha" in out and "sync-known" in out
