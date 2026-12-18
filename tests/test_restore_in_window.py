"""Coming back from a safety copy, in the window.

The copy could be downloaded in the window, but bringing it back
was a terminal step into a new folder the installed app would
never open -- so for the person who installed LIV as software, on
a new computer above all, the safety copy was a file they could
not use. Now the window checks the picked copy whole (the restore
engine's own hostile-input checks, the staged shelf really
opened), shows its real counts with nothing applied, and only an
explicit confirmation swaps it into the shelf's own folder, the
current shelf kept aside whole and named.
"""

import http.client
import json
import re
import time
import zipfile
from urllib.parse import urlencode

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.backup import create_backup
from cypherlibrary.display import DisplaySettings
from cypherlibrary.reading import ReadingState
from cypherlibrary.restorewindow import (
    MAX_WINDOW_RESTORE_BYTES, ShelfGate)

TEXT = b"The words of an original book kept on this shelf.\n" * 200
OTHER = b"A different original book, added after the copy.\n" * 200
BOUNDARY = "liv-test-boundary-7f3a"


def make_shelf(tmp_path, name="shelf"):
    shelf = tmp_path / name
    node = Node(name, path=shelf)
    identity = Identity.generate()
    record = node.add_work(
        TEXT, identity, title="The Kept Book", format="txt",
        license="Public domain")
    (shelf / "curator.key").write_text(identity.private_key_hex + "\n")
    ReadingState(shelf).set(record.work_id, "reading", 40, "midway")
    # The suite pins English; this person reads Portuguese, and
    # the saved choice rides the copy like the rest of the shelf.
    settings = DisplaySettings(shelf)
    settings.set(settings.text_size, settings.typeface,
                 settings.line_spacing, settings.theme,
                 settings.width, settings.alignment,
                 settings.paragraph_spacing, language="pt-BR")
    return shelf, node, identity, record


def request(base, method, path, body=None, content_type=None):
    conn = http.client.HTTPConnection(
        base.split("://", 1)[1], timeout=60)
    headers = {}
    if body is not None:
        headers["Content-Type"] = (
            content_type or "application/x-www-form-urlencoded")
    conn.request(method, path, body=body, headers=headers)
    response = conn.getresponse()
    data = response.read()
    out = (response.status, data)
    conn.close()
    return out


def field(page: bytes, name: str) -> str:
    match = re.search(
        rf'name="{name}" value="([^"]+)"'.encode(), page)
    assert match, f"no {name} field on the page"
    return match.group(1).decode()


def upload(base, token, data: bytes, filename="liv-backup.zip"):
    body = (
        f"--{BOUNDARY}\r\n"
        'Content-Disposition: form-data; name="token"\r\n\r\n'
        f"{token}\r\n"
        f"--{BOUNDARY}\r\n"
        'Content-Disposition: form-data; name="copy"; '
        f'filename="{filename}"\r\n'
        "Content-Type: application/zip\r\n\r\n").encode() \
        + data + f"\r\n--{BOUNDARY}--\r\n".encode()
    return request(
        base, "POST", "/backup/restore", body,
        f"multipart/form-data; boundary={BOUNDARY}")


def test_preview_then_confirm_restores_into_the_icons_shelf(tmp_path):
    shelf, node, identity, record = make_shelf(tmp_path)
    archive = tmp_path / "copy.zip"
    create_backup(shelf, archive, include_keys=True)
    # Life goes on after the copy: another book, progress moved.
    later = node.add_work(
        OTHER, identity, title="Added Later", format="txt",
        license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        server.reader.reading.set(
            record.work_id, "reading", 90, "almost")
        status, page = request(base, "GET", "/backup")
        assert status == 200
        assert 'action="/backup/restore"' in page.decode()
        status, preview = upload(
            base, field(page, "token"), archive.read_bytes())
        assert status == 200, preview.decode()[-1500:]
        text = preview.decode()
        # Real counts of the opened shelf, identity declared, and
        # nothing applied by looking.
        assert "1 obra inteira" in text
        assert "chave privada" in text
        assert "rede desligada" in text
        assert server.reader.node.has_work(later.work_id)
        token, pending = field(preview, "token"), field(
            preview, "pending")
        # The button alone confirms nothing.
        status, page = request(
            base, "POST", "/backup/restore/confirm",
            urlencode({"token": token, "pending": pending}))
        assert status == 400
        assert server.reader.node.has_work(later.work_id)
        started = time.monotonic()
        status, done = request(
            base, "POST", "/backup/restore/confirm",
            urlencode({"token": token, "pending": pending,
                       "confirm": "1"}))
        elapsed = time.monotonic() - started
        assert status == 200, done.decode()[-1500:]
        assert "A sua prateleira voltou" in done.decode()
        # This window already opens the restored shelf...
        assert server.reader.node.get_work(record.work_id) == TEXT
        assert not server.reader.node.has_work(later.work_id)
        assert server.reader.reading.get(
            record.work_id).percent == 40
        assert not server.reader.network.enabled
        assert not server.reader.network.running
        status, shelf_page = request(base, "GET", "/shelf")
        assert status == 200
        assert "The Kept Book" in shelf_page.decode()
        # ...and so does the icon: the same folder, opened fresh.
        fresh = Node("shelf", path=shelf)
        assert fresh.get_work(record.work_id) == TEXT
        assert ReadingState(shelf).get(record.work_id).percent == 40
        # The shelf that was there is kept aside whole, named on
        # the page, and really holds the later book.
        aside = [path for path in tmp_path.iterdir()
                 if "antes-da-restauracao" in path.name]
        assert len(aside) == 1
        assert str(aside[0]) in done.decode()
        assert Node("old", path=aside[0]).get_work(
            later.work_id) == OTHER
        # The one-time name is spent.
        status, _page = request(
            base, "POST", "/backup/restore/confirm",
            urlencode({"token": token, "pending": pending,
                       "confirm": "1"}))
        assert status == 400
        print(f"\nconfirm swap+reopen: {elapsed * 1000:.0f} ms")
    finally:
        server.shutdown()
        server.server_close()


def test_a_new_computers_empty_shelf_can_come_back(tmp_path):
    shelf, _node, _identity, record = make_shelf(tmp_path, "old")
    archive = tmp_path / "copy.zip"
    create_backup(shelf, archive, include_keys=True)
    empty = Node("shelf", path=tmp_path / "new")
    server, base = serve_reader_in_thread(empty)
    try:
        status, page = request(base, "GET", "/backup")
        assert status == 200
        assert 'action="/backup/restore"' in page.decode()
        status, preview = upload(
            base, field(page, "token"), archive.read_bytes())
        assert status == 200, preview.decode()[-1500:]
        status, done = request(
            base, "POST", "/backup/restore/confirm",
            urlencode({"token": field(preview, "token"),
                       "pending": field(preview, "pending"),
                       "confirm": "1"}))
        assert status == 200, done.decode()[-1500:]
        assert Node("shelf", path=tmp_path / "new").get_work(
            record.work_id) == TEXT
    finally:
        server.shutdown()
        server.server_close()


def test_hostile_and_broken_files_never_touch_the_shelf(tmp_path):
    shelf, node, _identity, record = make_shelf(tmp_path)
    archive = tmp_path / "copy.zip"
    create_backup(shelf, archive, include_keys=True)
    good = archive.read_bytes()
    # A traversal entry riding a real copy.
    hostile = tmp_path / "hostile.zip"
    with zipfile.ZipFile(archive) as source, \
            zipfile.ZipFile(hostile, "w") as out:
        for item in source.infolist():
            out.writestr(item.filename, source.read(item.filename))
        out.writestr("../escaped.txt", "outside")
    # Hashes that agree with each other, state no shelf can open:
    # a hand-made manifest faithfully hashing garbage.
    import hashlib
    garbage = b"{not json at all"
    fake = tmp_path / "fake.zip"
    with zipfile.ZipFile(archive) as source:
        entries = {item.filename: source.read(item.filename)
                   for item in source.infolist()}
    manifest = json.loads(entries["cypherlibrary-backup.json"])
    manifest["files"] = [entry for entry in manifest["files"]
                         if entry["path"] != "trust.json"]
    manifest["files"].append(
        {"path": "trust.json", "size": len(garbage),
         "sha256": hashlib.sha256(garbage).hexdigest()})
    entries["cypherlibrary-backup.json"] = json.dumps(manifest).encode()
    entries["trust.json"] = garbage
    with zipfile.ZipFile(fake, "w") as out:
        for name, data in entries.items():
            out.writestr(name, data)
    server, base = serve_reader_in_thread(node)
    try:
        _status, page = request(base, "GET", "/backup")
        token = field(page, "token")
        for data in (b"not a zip at all" * 100,
                     good[:200],          # cut before its catalog
                     hostile.read_bytes(),
                     fake.read_bytes()):
            started = time.monotonic()
            status, answer = upload(base, token, data)
            elapsed = time.monotonic() - started
            assert status == 400, answer.decode()[-1200:]
            assert "nada na sua prateleira foi mudado" in \
                answer.decode()
            assert server.reader.node.get_work(record.work_id) == TEXT
            assert not (tmp_path / "escaped.txt").exists()
            assert server.reader._pending_restore is None
            print(f"\nrefused {len(data)} bytes in "
                  f"{elapsed * 1000:.0f} ms")
        # No token, no bytes written, however good the copy is.
        status, _answer = upload(base, "wrong-token", good)
        assert status == 403
        assert not list(tmp_path.glob(".shelf.liv-restore*"))
        # Cancel throws the checked copy away.
        status, preview = upload(base, token, good)
        assert status == 200
        staging = server.reader._pending_restore.staging
        assert staging.exists()
        status, _page = request(
            base, "POST", "/backup/restore/cancel",
            urlencode({"token": field(preview, "token"),
                       "pending": field(preview, "pending")}))
        assert status == 200 and not staging.exists()
        assert server.reader.node.get_work(record.work_id) == TEXT
    finally:
        server.shutdown()
        server.server_close()


def test_the_window_cap_is_declared_and_the_gate_excludes():
    assert MAX_WINDOW_RESTORE_BYTES == 16 * 1024**3
    gate = ShelfGate()
    with gate.shared():
        with gate.shared():      # pages never wait for each other
            pass
    with gate.exclusive():
        pass
    with gate.shared():
        pass
