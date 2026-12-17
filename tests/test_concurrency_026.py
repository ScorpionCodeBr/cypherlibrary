"""Cycle 0.2.6: sync threads against the reader and peer server.

Hidden rigorous clients reproduced the grave one: background sync
mutates ``node.records`` (and every sibling container) while
``/catalog`` and ``Reader.home()`` iterate the same dicts, so an
insertion landing mid-listing raised ``RuntimeError: dictionary
changed size during iteration`` in the reading thread -- and with
no exception handler at the top of ``do_GET``, the connection was
simply cut, no answer at all. The containers now carry the node's
one reentrant lock and answer listings from snapshots
(sharedstate.py), and both servers answer a clean 500 instead of
cutting the wire.

The small sisters, also reproduced: a 33-field network form
(``parse_qs`` past ``max_num_fields``), a 5,000-digit image index
(``int()``'s digit limit), and a superscript-two index
(``isdigit()`` True, ``int()`` raises) each cut the connection;
and a sync redirect could carry embedded credentials or port
99999 through the http-to-https upgrade branch.
"""

import hashlib
import http.client
import json
import socket
import sys
import threading
import urllib.request

import pytest

from cypherlibrary import IntegrityError, Node
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.holepunch import PunchError, parse_peer_spec
from cypherlibrary.httpserver import CleanFailure
from cypherlibrary.network import _parse_host_port
from cypherlibrary.node import _SameOriginRedirect
from cypherlibrary.reader import Reader, make_reader_server
from cypherlibrary.stun import StunError, parse_server_spec
from cypherlibrary.work import Manifest


@pytest.fixture(autouse=True)
def _portuguese_first(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)


def _work_id(i):
    return "cl1-" + hashlib.sha256(str(i).encode()).hexdigest()


def _record(i):
    return CatalogRecord(work_id=_work_id(i), title=f"Book {i}",
                         author="A. Writer", language="en")


def _seeded(count=600):
    node = Node()
    for i in range(count):
        node.records[f"r{i}"] = _record(i)
        cid = hashlib.sha256(f"chunk{i}".encode()).hexdigest()
        node.chunks[cid] = b"pages"
        node.manifests[_work_id(i)] = Manifest(
            work_id=_work_id(i), size=5, chunk_size=5,
            chunk_ids=[cid])
        node.pinned.add(_work_id(i))
    return node


# -- the mechanism, deterministically --------------------------------
# A plain dict raises RuntimeError on exactly this shape, every
# time, no threads needed: size changes mid-iteration. These are
# the regression that cannot flake; the threaded test below then
# proves the real servers' paths under a real writer.

def test_listing_survives_mutation_mid_iteration():
    node = _seeded(50)
    seen = []
    for record in node.records.values():
        seen.append(record.title)
        node.records["late"] = _record(9999)   # insert mid-listing
        node.records.pop("r0", None)           # and delete
    assert len(seen) == 50  # one coherent moment, the one listed
    assert "late" in node.records
    # The index followed both mutations, not just the dict.
    assert node.records_for(_work_id(9999))
    assert node.records_for(_work_id(0)) == []


def test_every_shared_container_lists_a_snapshot():
    node = _seeded(30)
    node.declined.add(_work_id(1))
    node.trust_list.block("b" * 64)
    for listing, mutate in (
            (lambda: node.chunks.items(),
             lambda: node.chunks.__setitem__("f" * 64, b"x")),
            (lambda: node.manifests.values(),
             lambda: node.pending.__setitem__(
                 _work_id(7), node.manifests[_work_id(7)])),
            (lambda: iter(node.pinned),
             lambda: node.pinned.add(_work_id(4242))),
            (lambda: iter(node.declined),
             lambda: node.declined.add(_work_id(4243))),
            (lambda: iter(node.trust_list.blocked),
             lambda: node.trust_list.block("a" * 64)),
    ):
        for _ in listing():
            mutate()
    # Views are still views (of the snapshot): algebra keeps working.
    assert node.chunks.keys() == set(node.chunks)
    assert node.pinned - set(node.manifests) == {_work_id(4242)}


def test_catalog_lock_is_released_before_the_real_work():
    """Snapshots under the lock, validating/serializing after it: a
    large catalog must never stall a sync for more than the copies,
    and no I/O or rendering runs under the state lock."""
    node = _seeded(5)
    acquired = []

    def validate():
        def grab():
            got = node._state_lock.acquire(timeout=2)
            acquired.append(got)
            if got:
                node._state_lock.release()
        thread = threading.Thread(target=grab)
        thread.start()
        thread.join()
        return False

    node.records["r0"].validate = validate
    status, _payload = node.handle_get("/catalog")
    assert status == 200
    assert acquired and all(acquired)


# -- the real shape: a writer against catalog, home, search ---------

def test_sync_writer_against_catalog_home_search_and_health():
    node = _seeded(600)
    reader = Reader(node)
    stop = threading.Event()
    failures = []
    writes = [0]

    def writer():
        i = 0
        try:
            while not stop.is_set():
                i += 1
                key = f"sync{i % 200}"
                node.records[key] = _record(10_000 + i % 200)
                cid = hashlib.sha256(f"s{i % 200}".encode()).hexdigest()
                node.chunks[cid] = b"new pages"
                node.pending[_work_id(10_000 + i % 200)] = Manifest(
                    work_id=_work_id(10_000 + i % 200), size=9,
                    chunk_size=9, chunk_ids=[cid])
                node.pinned.add(_work_id(10_000 + i % 200))
                node._record_holdings(
                    {_work_id(i % 600): [f"shelf-{i % 40}"]},
                    served=True)
                if i % 3 == 0:  # deletions change sizes too
                    node.records.pop(f"sync{(i + 100) % 200}", None)
                    node.chunks.pop(hashlib.sha256(
                        f"s{(i + 100) % 200}".encode()).hexdigest(),
                        None)
                    node.pinned.discard(_work_id(10_000 + (i + 100) % 200))
                writes[0] = i
        except BaseException as error:  # noqa: BLE001 - reported below
            failures.append(("writer", error))

    def run(name, work, rounds):
        def target():
            try:
                for _ in range(rounds):
                    work()
            except BaseException as error:  # noqa: BLE001
                failures.append((name, error))
        return threading.Thread(target=target)

    old_interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-5)  # invite the interleavings in
    threads = [threading.Thread(target=writer)]
    readers = [
        run("catalog", lambda: node.handle_get("/catalog"), 30),
        run("info", lambda: node.handle_get("/info"), 30),
        run("home", reader.home, 12),
        run("search", lambda: node.search("book"), 30),
        run("health", node.replication_health, 6),
        run("stats", node.stats, 30),
    ]
    try:
        for thread in threads + readers:
            thread.start()
        for thread in readers:
            thread.join(timeout=60)
    finally:
        stop.set()
        sys.setswitchinterval(old_interval)
        for thread in threads:
            thread.join(timeout=10)
    assert not any(t.is_alive() for t in readers), "a reader hung"
    assert writes[0] > 100, "the writer never really ran"
    assert failures == []
    # Still coherent afterwards: index and dict agree.
    for i in range(0, 600, 37):
        assert node.records_for(_work_id(i))


def test_fulltext_search_against_saves(tmp_path):
    from cypherlibrary.fulltext import FullTextIndex
    index = FullTextIndex(tmp_path)
    failures = []
    stop = threading.Event()

    def putter():
        try:
            i = 0
            while not stop.is_set():
                i += 1
                index.put(_work_id(i % 300), "txt",
                          [("h", f"words {i} " * 20)])
                index.discard(_work_id((i + 150) % 300))
        except BaseException as error:  # noqa: BLE001
            failures.append(error)

    thread = threading.Thread(target=putter)
    thread.start()
    try:
        for _ in range(12):
            index.save_if_dirty()
            len(index)
            index.total_chars
    finally:
        stop.set()
        thread.join(timeout=10)
    assert failures == []
    index.save_if_dirty()
    assert len(FullTextIndex(tmp_path)) == len(index)


# -- clean 500s --------------------------------------------------------

class _Fake(CleanFailure):
    command = "GET"
    path = "/shelf"
    close_connection = False

    def __init__(self):
        self._headers_buffer = [b"HTTP/1.1 200 OK\r\n"]
        self.answered_500 = 0

    def send_500(self):
        self.answered_500 += 1


def test_guard_keeps_the_three_endings_apart(capsys):
    gone = _Fake()
    gone.run_guarded(
        lambda: (_ for _ in ()).throw(BrokenPipeError()),
        gone.send_500)
    assert gone.answered_500 == 0 and gone.close_connection

    started = _Fake()

    def half_sent():
        started._headers_flushed = True
        raise RuntimeError("mid-response")
    started.run_guarded(half_sent, started.send_500)
    assert started.answered_500 == 0 and started.close_connection

    bug = _Fake()
    bug.run_guarded(
        lambda: (_ for _ in ()).throw(RuntimeError("boom")),
        bug.send_500)
    assert bug.answered_500 == 1
    assert bug._headers_buffer == []  # the failed answer's headers
    assert "RuntimeError" in capsys.readouterr().err


def _serve(server):
    thread = threading.Thread(target=server.serve_forever,
                              daemon=True)
    thread.start()
    return server.server_address[1]


def _request(port, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


def _raw(port, request: bytes) -> bytes:
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        s.sendall(request)
        chunks = []
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
    return b"".join(chunks)


def test_reader_bug_answers_a_plain_portuguese_500(tmp_path, capsys):
    server = make_reader_server(Node(path=tmp_path), port=0,
                                data_dir=str(tmp_path))
    port = _serve(server)
    try:
        def boom(*args, **kwargs):
            raise RuntimeError("secret internal detail /home/x")
        server.reader.home = boom
        status, body = _request(port, "GET", "/shelf")
        assert status == 500
        text = body.decode("utf-8")
        assert "Algo deu errado" in text
        assert "você" in text
        assert "Traceback" not in text
        assert "secret internal detail" not in text
        # The operator's stderr names it; the browser never saw it.
        assert "RuntimeError" in capsys.readouterr().err
        # And the shelf is still serving afterwards.
        assert _request(port, "GET", "/help")[0] == 200
    finally:
        server.shutdown()
        server.server_close()


def test_peer_server_bug_answers_short_json_500(capsys):
    node = _seeded(3)
    server = node.make_server(port=0, rate_limiter=False)
    port = _serve(server)
    try:
        def boom(path):
            raise RuntimeError("secret internal detail")
        node._handle_get = boom
        status, body = _request(port, "GET", "/catalog")
        assert status == 500
        assert json.loads(body) == {"error": "internal error"}
        assert b"secret" not in body and b"Traceback" not in body
        # Relay and punch call handle_get directly: same answer.
        assert node.handle_get("/catalog") == (
            500, {"error": "internal error"})
        # A failure outside handle_get (the HTTP layer itself) is
        # the guard's: still JSON, still no cut connection.
        node.handle_get = boom
        status, body = _request(port, "GET", "/catalog")
        assert status == 500
        assert json.loads(body) == {"error": "internal error"}
        capsys.readouterr()
    finally:
        server.shutdown()
        server.server_close()


# -- malformed requests get answers ------------------------------------

def test_malformed_reader_requests_are_answered_not_cut(tmp_path):
    server = make_reader_server(Node(path=tmp_path), port=0,
                                data_dir=str(tmp_path))
    port = _serve(server)
    try:
        # 33 fields: parse_qs raises past max_num_fields=32. 413,
        # the same answer the write form already gave.
        body = "&".join(f"f{i}=x" for i in range(33)).encode()
        status, _ = _request(
            port, "POST", "/network/enable", body=body,
            headers={"Content-Type":
                     "application/x-www-form-urlencoded"})
        assert status == 413
        work = _work_id(1)
        # 5,000 digits trip int()'s own limit; simply no such image.
        status, _ = _request(
            port, "GET", f"/image/{work}/" + "9" * 5000)
        assert status == 404
        # A superscript two on the wire (latin-1 byte): isdigit()
        # says yes, int() raises. Also no such image.
        raw = _raw(port, b"GET /image/" + work.encode()
                   + b"/\xb2 HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                     b"Connection: close\r\n\r\n")
        assert raw.split(b"\r\n", 1)[0].endswith(b"404 Not Found")
        # Honest shapes still route as before.
        assert _request(port, "GET", f"/image/{work}/0")[0] == 404
        assert _request(port, "GET", "/shelf")[0] == 200
    finally:
        server.shutdown()
        server.server_close()


def test_unicode_digit_sisters_in_the_parsers():
    assert _parse_host_port("host:²") is None
    assert _parse_host_port("host:" + "9" * 40) is None
    assert _parse_host_port("host:8788") == ("host", 8788)
    with pytest.raises(PunchError):
        parse_peer_spec("127.0.0.1:²")
    with pytest.raises(PunchError):
        parse_peer_spec("127.0.0.1:" + "9" * 5000)
    with pytest.raises(StunError):
        parse_server_spec("127.0.0.1:²")
    with pytest.raises(StunError):
        parse_server_spec("127.0.0.1:" + "9" * 5000)


# -- redirects ----------------------------------------------------------

def _redirect(old, new):
    return _SameOriginRedirect().redirect_request(
        urllib.request.Request(old), None, 302, "Found", {}, new)


@pytest.mark.parametrize("new", [
    "https://user:pass@shelf.example/catalog",  # credentials
    "https://user@shelf.example/catalog",
    "https://@shelf.example/catalog",           # empty userinfo
    "http://user:pass@shelf.example:8788/catalog",
    "https://shelf.example:99999/catalog",      # past 65535
    "https://shelf.example:0/catalog",          # names no shelf
    "https://shelf.example:65536/catalog",
])
def test_redirect_refuses_credentials_and_impossible_ports(new):
    with pytest.raises(IntegrityError):
        _redirect("http://shelf.example:8788/catalog", new)


@pytest.mark.parametrize("old,new", [
    # The upgrade this handler exists to allow, implicit 443 and
    # all -- a shelf behind a reverse proxy on 443 is documented
    # use, which is also why gossip does not skip ports under 1024.
    ("http://shelf.example:8788/catalog",
     "https://shelf.example/catalog"),
    ("http://shelf.example:8788/catalog",
     "https://shelf.example:8443/catalog"),
    ("http://shelf.example:8788/catalog",
     "http://shelf.example:8788/other"),
    ("https://shelf.example/catalog",
     "https://shelf.example:443/other"),
])
def test_honest_redirects_still_follow(old, new):
    assert _redirect(old, new).full_url == new
