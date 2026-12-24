"""Damaged manifests/pinned/peers files must be named, never silent.

Hidden clients, 2026-12-24 (technical persona, finding A1):
with manifests.json, pinned.json, or peers.json corrupted, the
reader showed no banner and named no file; a damaged
manifests.json made the home page present a stocked shelf as
virgin ("0 works held here", stocking offered again) and /read
answered a false "may have been removed" 404, while the first
save overwrote the damaged bytes with the empty in-memory
state. These tests lock the naming and the preservation in,
mirroring test_records_damage_notice.py.
"""

import json

from cypherlibrary import Identity, Node, cli
from cypherlibrary.reader import Reader

DATA = b"A document worth keeping, copied many times over. " * 10
DAMAGED = b"{ this is not a state list !!!"


def _seeded_shelf(tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    record = node.add_work(DATA, Identity.generate(),
                           title="Worth Keeping",
                           author="A. Writer", format="txt")
    del node
    return shelf, record.work_id


def _damage(shelf, filename):
    (shelf / filename).write_bytes(DAMAGED)
    return DAMAGED


def test_unreadable_manifests_file_is_named_and_preserved(tmp_path):
    shelf, _work_id = _seeded_shelf(tmp_path)
    damaged = _damage(shelf, "manifests.json")
    node = Node("shelf", path=shelf)
    assert node.state_files_unreadable == ["manifests.json"]
    assert "manifests.json" in node.stats()["state_files_unreadable"]
    # A save in this process must leave the damaged bytes alone.
    node.add_work(b"another work", Identity.generate(),
                  title="Other", format="txt")
    assert (shelf / "manifests.json").read_bytes() == damaged


def test_unreadable_pinned_and_peers_are_named_and_preserved(tmp_path):
    shelf, _work_id = _seeded_shelf(tmp_path)
    _damage(shelf, "pinned.json")
    _damage(shelf, "peers.json")
    node = Node("shelf", path=shelf)
    assert node.state_files_unreadable == ["pinned.json", "peers.json"]
    node.add_work(b"another work", Identity.generate(),
                  title="Other", format="txt")
    assert (shelf / "pinned.json").read_bytes() == DAMAGED
    assert (shelf / "peers.json").read_bytes() == DAMAGED


def test_reader_pages_name_the_damaged_file(tmp_path):
    shelf, _work_id = _seeded_shelf(tmp_path)
    _damage(shelf, "manifests.json")
    node = Node("shelf", path=shelf)
    page = Reader(node).vitrine_page().decode("utf-8")
    assert "manifests.json" in page
    assert "is damaged" in page
    assert "books were not deleted" in page
    from cypherlibrary.i18n import translate
    assert "danificado" in translate(
        "pt-BR", "A shelf file is damaged: {0}.")
    assert "não foram apagados" in translate(
        "pt-BR",
        "That file could not be read, so this shelf may look "
        "emptier than it is, and a book may look missing when "
        "it is not. Your books were not deleted, and the "
        "damaged file was left untouched. Make a safety copy, "
        "then ask for help or restore from a safety copy "
        "(Safety copy page).")


def test_read_of_held_work_does_not_claim_removed_when_manifests_damaged(
        tmp_path):
    shelf, work_id = _seeded_shelf(tmp_path)
    _damage(shelf, "manifests.json")
    node = Node("shelf", path=shelf)
    reader = Reader(node)
    # The work page is where the false "removed" story showed:
    # whatever it answers, it must name the damaged file and
    # never say the book may have been removed.
    page = reader.work_page(work_id)
    if page is not None:
        text = page.decode("utf-8")
        assert "manifests.json" in text
        assert "Pode ter sido removido" not in text


def test_http_read_404_names_manifests_damage(tmp_path):
    import threading
    import urllib.error
    import urllib.request

    from cypherlibrary.reader import make_reader_server
    shelf, work_id = _seeded_shelf(tmp_path)
    _damage(shelf, "manifests.json")
    node = Node("shelf", path=shelf)
    server = make_reader_server(node, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    try:
        try:
            urllib.request.urlopen(
                f"http://127.0.0.1:{port}/read/{work_id}", timeout=10)
            text = ""
            status = 200
        except urllib.error.HTTPError as error:
            status = error.code
            text = error.read().decode("utf-8")
        if status == 404:
            assert "manifests.json" in text
            assert "may have been removed" not in text
            assert "Pode ter sido removido" not in text
        else:
            # A page that opens the work some other way must
            # still carry the damage banner naming the file.
            assert "manifests.json" in text
    finally:
        server.shutdown()
        server.server_close()


def test_cli_stats_warns_about_damaged_state_files(tmp_path, capsys):
    shelf, _work_id = _seeded_shelf(tmp_path)
    _damage(shelf, "manifests.json")
    assert cli.main(["--data", str(shelf), "stats"]) == 0
    captured = capsys.readouterr()
    assert "state_files_unreadable" in captured.out
    assert "manifests.json" in captured.err


def test_healthy_shelf_names_nothing(tmp_path):
    shelf, _work_id = _seeded_shelf(tmp_path)
    node = Node("shelf", path=shelf)
    assert node.state_files_unreadable == []
    assert "state_files_unreadable" not in node.stats()
    page = Reader(node).vitrine_page().decode("utf-8")
    assert "danificado: manifests.json" not in page


def test_valid_json_that_is_not_a_list_is_unreadable(tmp_path):
    shelf, _work_id = _seeded_shelf(tmp_path)
    (shelf / "peers.json").write_text(
        json.dumps({"not": "a list"}), encoding="utf-8")
    node = Node("shelf", path=shelf)
    assert node.state_files_unreadable == ["peers.json"]


def test_unreadable_collections_file_is_named_and_preserved(tmp_path):
    shelf, _work_id = _seeded_shelf(tmp_path)
    damaged = _damage(shelf, "collections.json")
    node = Node("shelf", path=shelf)
    assert node.state_files_unreadable == ["collections.json"]
    assert "collections.json" in node.stats()["state_files_unreadable"]
    page = Reader(node).vitrine_page().decode("utf-8")
    assert "collections.json" in page
    node.add_work(b"another work", Identity.generate(),
                  title="Other", format="txt")
    assert (shelf / "collections.json").read_bytes() == damaged


def test_unreadable_pending_file_is_named_and_preserved(tmp_path):
    shelf, _work_id = _seeded_shelf(tmp_path)
    damaged = _damage(shelf, "pending.json")
    node = Node("shelf", path=shelf)
    assert node.state_files_unreadable == ["pending.json"]
    page = Reader(node).vitrine_page().decode("utf-8")
    assert "pending.json" in page
    node.add_work(b"another work", Identity.generate(),
                  title="Other", format="txt")
    assert (shelf / "pending.json").read_bytes() == damaged


def test_records_banner_names_records_json(tmp_path):
    shelf, _work_id = _seeded_shelf(tmp_path)
    (shelf / "records.json").write_bytes(DAMAGED)
    node = Node("shelf", path=shelf)
    page = Reader(node).vitrine_page().decode("utf-8")
    assert "records.json" in page
