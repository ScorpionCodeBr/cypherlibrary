"""Backup and the data folder, inside the window.

The engine existed (``backup``/``restore``), but only a terminal
could reach it: no page said where the shelf lives or offered a
safety copy, so a person who installed LIV as software -- no
terminal, by design -- had no way to protect their own books,
articles, and key before changing computers, and no page showed
which version they were running either. The backup page now names
the real folder, downloads one complete archive, and says plainly
that the file carries the private key and that restoring is still
a terminal step. The archive is never a plain GET: it takes the
same per-process form token as every other door another website
must not open.
"""

import http.client
import re
import zipfile
from io import BytesIO
from urllib.parse import urlencode

from cypherlibrary import Identity, Node, __version__, serve_reader_in_thread
from cypherlibrary.backup import restore_backup
from cypherlibrary.display import DisplaySettings
from cypherlibrary.reader import Reader

TEXT = b"The words of an original article kept on this shelf.\n" * 30


def make_shelf(tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    identity = Identity.generate()
    record = node.add_work(
        TEXT, identity, title="My Own Article", format="txt",
        license="Public domain")
    (shelf / "curator.key").write_text(identity.private_key_hex + "\n")
    return shelf, node, identity, record


def request(base, method, path, body=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1], timeout=30)
    headers = ({"Content-Type": "application/x-www-form-urlencoded"}
               if body is not None else {})
    conn.request(method, path, body=body, headers=headers)
    response = conn.getresponse()
    data = response.read()
    out = (response.status,
           {k.lower(): v for k, v in response.getheaders()}, data)
    conn.close()
    return out


def token_of(page: bytes) -> str:
    match = re.search(rb'name="token" value="([^"]+)"', page)
    assert match, "the backup form carries no form token"
    return match.group(1).decode()


def test_backup_downloaded_in_the_window_restores_the_shelf(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    server, base = serve_reader_in_thread(node)
    try:
        status, _headers, page = request(base, "GET", "/backup")
        assert status == 200
        status, headers, data = request(
            base, "POST", "/backup",
            urlencode({"token": token_of(page)}))
    finally:
        server.shutdown()
        server.server_close()
    assert status == 200
    assert headers["content-type"] == "application/zip"
    assert "attachment" in headers["content-disposition"]
    assert ".zip" in headers["content-disposition"]
    assert headers["cache-control"] == "no-store"
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["content-security-policy"] == "sandbox"
    with zipfile.ZipFile(BytesIO(data)) as archive:
        names = archive.namelist()
    # The complete copy: state, the work's bytes, and the identity
    # -- a backup that quietly dropped the key would restore a
    # stranger who cannot sign as this shelf again.
    assert "records.json" in names
    assert "curator.key" in names
    assert any(name.startswith("chunks/") for name in names)
    # Local network state never rides along, so a restored shelf
    # starts with the network off, whatever this one had chosen.
    assert "network.json" not in names

    # The oracle is a restored shelf, not the archive's own say-so:
    # a fresh folder, the article readable whole, the same key.
    archive_path = tmp_path / "liv-backup.zip"
    archive_path.write_bytes(data)
    restored_dir = tmp_path / "restored"
    report = restore_backup(archive_path, restored_dir)
    assert report.includes_keys
    restored = Node("restored", path=restored_dir)
    assert restored.get_work(record.work_id) == TEXT
    assert [r.title for r in restored.records_for(record.work_id)] == [
        "My Own Article"]
    assert (restored_dir / "curator.key").read_text().strip() == \
        identity.private_key_hex
    reader = Reader(restored)
    assert not reader.network.enabled
    assert "My Own Article" in reader.home().decode()


def test_the_archive_is_never_a_plain_get_or_a_tokenless_post(tmp_path):
    _shelf, node, _identity, _record = make_shelf(tmp_path)
    server, base = serve_reader_in_thread(node)
    try:
        # GET is the page a person reads, never the file: a link,
        # a prefetcher, or another site's <img> gets no archive.
        status, headers, page = request(base, "GET", "/backup")
        assert status == 200
        assert headers["content-type"].startswith("text/html")
        assert not page.startswith(b"PK")
        assert "curator.key" not in page.decode()
        for body in ("", urlencode({"token": "invented"})):
            status, headers, data = request(base, "POST", "/backup", body)
            assert status == 403
            assert not data.startswith(b"PK")
            assert headers["content-type"].startswith("text/html")
    finally:
        server.shutdown()
        server.server_close()


def test_page_names_the_folder_the_key_warning_and_the_restore_limit(
        tmp_path):
    shelf, node, _identity, _record = make_shelf(tmp_path)
    page = Reader(node).backup_page().decode()
    assert str(shelf) in page
    assert "private key" in page
    assert "not encrypted" in page
    assert "never share" in page
    # Restoring is not dressed up as a button that does not exist.
    assert "terminal" in page
    assert "restore" in page
    assert "<script" not in page
    # Reachable from the pages a person already opens, and now
    # also the twelfth item of the main navigation itself (see
    # test_help_manual_and_backup.py): hidden behind Help and
    # Display, the person who needed it could not find it.
    reader = Reader(node)
    assert 'href="/backup"' in reader.help_page().decode()
    assert 'href="/backup"' in reader.display_page().decode()


def test_portuguese_page_speaks_to_the_person_who_installed_it(tmp_path):
    shelf, node, _identity, _record = make_shelf(tmp_path)
    settings = DisplaySettings(shelf)
    settings.language = "pt-BR"
    page = Reader(node, display=settings).backup_page().decode()
    assert "Cópia de segurança" in page
    assert str(shelf) in page
    assert "chave privada" in page
    assert "não é criptografado" in page
    assert "nunca compartilhe" in page
    assert "Baixar a cópia de segurança" in page
    assert "private key" not in page


def test_an_empty_or_memory_shelf_offers_no_archive_it_cannot_make(
        tmp_path):
    empty = Node("empty", path=tmp_path / "empty")
    page = Reader(empty).backup_page().decode()
    assert str(tmp_path / "empty") in page
    assert 'action="/backup"' not in page
    memory = Reader(Node("memory")).backup_page().decode()
    assert 'action="/backup"' not in memory


def test_every_page_says_which_version_this_is(tmp_path):
    _shelf, node, _identity, _record = make_shelf(tmp_path)
    reader = Reader(node)
    for page in (reader.home(), reader.help_page(),
                 reader.display_page(), reader.backup_page()):
        assert f"LIV {__version__}" in page.decode()
