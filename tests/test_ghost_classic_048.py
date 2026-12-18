"""A bundled classic left incomplete can come back in one click.

The technical hidden client on 0.4.7 deleted one chunk from a
bundled classic (and, separately, filled the disk during the
starter save): the book stayed in the catalog, could not be read,
and its page told a non-technical reader to run ``sync`` /
``sync-known`` in a terminal -- with no repair button at all,
although the exact bytes ship with the software and
``restore_starter_work`` already knew how to put them back. A full
disk during the starter button also answered with the generic
internal-error page, which claimed the books were untouched.

Now a bundled starter work that is not held and was not removed by
the reader offers one plain button that restores it from the LIV
itself, catalog-only wording carries no terminal jargon, and a
save the disk refuses is explained in plain words. A book the
reader removed on purpose is unchanged: it stays removed, and the
only way back is still the reader's own explicit click.
"""

import http.client
import re
import time
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.reader import Reader
from cypherlibrary.starter import seed_starter

BUTTON_PT = "Trazer de volta do próprio LIV"


@pytest.fixture(autouse=True)
def _no_language_pin(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _seeded(tmp_path):
    node = Node(path=tmp_path / "shelf", name="ghost")
    seed_starter(node, Identity.generate())
    classic = min((r for r in node.records.values()
                   if "classic" in r.tags), key=lambda r: r.size)
    assert node.has_work(classic.work_id)
    return node, classic


def _request(base, method, path, fields=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=30)
    body = (urllib.parse.urlencode(fields)
            if fields is not None else None)
    conn.request(method, path, body=body, headers=(
        {"Content-Type": "application/x-www-form-urlencoded"}
        if body is not None else {}))
    response = conn.getresponse()
    text = response.read().decode("utf-8", "replace")
    headers = dict(response.getheaders())
    conn.close()
    return response.status, headers, text


def _token(page):
    return re.search(r'name="token" value="([^"]+)"', page).group(1)


def test_deleted_chunk_classic_offers_one_click_restore(tmp_path):
    node, classic = _seeded(tmp_path)
    chunk = node.manifests[classic.work_id].chunk_ids[0]
    (node.path / "chunks" / chunk).unlink()
    reopened = Node(path=node.path, name="ghost")
    assert not reopened.has_work(classic.work_id)
    assert classic.work_id not in reopened.declined
    assert reopened.records_for(classic.work_id)

    server, base = serve_reader_in_thread(reopened)
    try:
        status, _, page = _request(base, "GET",
                                   f"/work/{classic.work_id}")
        assert status == 200
        assert BUTTON_PT in page
        assert f'action="/restore/{classic.work_id}"' in page
        assert "sync-known" not in page
        assert "<code>sync</code>" not in page
        # Looking at the page repaired nothing by itself.
        assert not reopened.has_work(classic.work_id)

        status, headers, _ = _request(
            base, "POST", f"/restore/{classic.work_id}",
            {"token": _token(page)})
        assert status == 303
        assert headers["Location"] == f"/work/{classic.work_id}"
        assert reopened.has_work(classic.work_id)
        status, _, page = _request(base, "GET",
                                   f"/read/{classic.work_id}")
        assert status == 200 and classic.title in page
    finally:
        server.shutdown()
    # The repair is on disk, not only in that process.
    assert Node(path=node.path, name="ghost").has_work(
        classic.work_id)


def test_removed_classic_gets_no_ghost_button_and_stays_removed(
        tmp_path):
    node, classic = _seeded(tmp_path)
    node.unpin(classic.work_id)
    reader = Reader(node)
    page = reader.work_page(classic.work_id).decode()
    assert BUTTON_PT not in page
    assert "Você removeu este livro" in page
    assert not node.has_work(classic.work_id)
    assert classic.work_id in node.declined


def test_catalog_only_stranger_has_no_terminal_jargon():
    origin = Node(name="ghost-origin")
    record = origin.add_work(
        "Longe daqui.\n".encode(), Identity.generate(),
        title="Longe Daqui", format="txt", language="pt",
        license="Public domain")
    node = Node(name="ghost-reader", accept_work=lambda r: False)
    node.sync_from(origin)  # catalog replicates, chunks do not
    assert not node.has_work(record.work_id)
    reader = Reader(node)
    page = reader.work_page(record.work_id).decode()
    assert BUTTON_PT not in page  # not bundled: nothing to restore
    assert "sync-known" not in page
    assert "<code>sync</code>" not in page
    # Honest about the opt-in network: off unless switched on.
    assert "fica desligada a menos que você ligue" in page
    assert "sincronize de outra prateleira" not in (
        reader.home().decode() + page)


def test_full_disk_on_starter_button_is_explained_in_portuguese(
        monkeypatch):
    def full(self, progress=None):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(Reader, "seed_starter_works", full)
    server, base = serve_reader_in_thread(Node(name="ghost-full"))
    try:
        _, _, home = _request(base, "GET", "/")
        status, _, waiting = _request(base, "POST", "/starter-works",
                                      {"token": _token(home)})
        # The click is answered at once (0.4.13); the disk refuses
        # the step its refresh claims, and that answer is the one
        # that must explain itself.
        assert status == 200
        step = re.search(
            r'<meta http-equiv="refresh" content="0; url=([^"]+)">',
            waiting).group(1)
        # The work runs in the background now (2026-12-18): follow
        # the state page to the refusal it lands on.
        deadline = time.monotonic() + 60
        while True:
            status, _, page = _request(base, "GET", step)
            if status != 200 or time.monotonic() > deadline:
                break
            time.sleep(0.05)
    finally:
        server.shutdown()
    assert status == 400
    assert "o disco pode estar cheio" in page
    assert "Libere espaço e tente de novo" in page
    for jargon in ("No space left", "Errno", "Traceback",
                   "Seus livros não foram tocados"):
        assert jargon not in page


def test_full_disk_on_restore_click_is_explained_in_portuguese(
        tmp_path, monkeypatch):
    node, classic = _seeded(tmp_path)
    chunk = node.manifests[classic.work_id].chunk_ids[0]
    (node.path / "chunks" / chunk).unlink()
    reopened = Node(path=node.path, name="ghost")

    def full(self, work_id):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(Reader, "restore_work", full)
    server, base = serve_reader_in_thread(reopened)
    try:
        _, _, page = _request(base, "GET", f"/work/{classic.work_id}")
        status, _, page = _request(
            base, "POST", f"/restore/{classic.work_id}",
            {"token": _token(page)})
    finally:
        server.shutdown()
    assert status == 400
    assert "o disco pode estar cheio" in page
    assert "No space left" not in page and "Errno" not in page
