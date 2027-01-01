"""0.42.38: a dripping peer's headers meet the total bound too.

The 0.42.31 fix bounded a response's *body*: one response must
finish within ``RESPONSE_TOTAL_TIMEOUT_FACTOR`` inactivity
windows, checked between arrivals of bytes. Its own docstring
stated the remaining limit plainly -- a peer dripping its
*headers* one byte at a time was bounded only by the inactivity
timeout inside the HTTP parser, because the opener returns no
control until the headers are complete. Hidden clients on
0.42.36 measured exactly that: an 82-second header drip (and a
142-second body drip behind it) ending rc 0.

The open now runs under the same total deadline as the body --
one deadline spans headers, any redirects the opener follows,
and the body -- so a header drip fails the round like a body
drip does, and its works stay pending for another peer. An
honest peer whose headers merely arrive in small, slow pieces
inside the bound syncs exactly as before, byte for byte.

Honest limit: the abandoned open keeps running on a daemon
worker thread until the peer closes or its socket times out;
the sync no longer waits for it, but the thread and socket are
reclaimed by the peer's behaviour, not by the deadline.
"""

import socket
import threading
import time

import pytest

from cypherlibrary import Identity, IntegrityError, Node, serve_in_thread

DATA = b"Capitu olhou para Bentinho. " * 40


def _serve_raw(handler):
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(8)
    port = server.getsockname()[1]

    def run():
        while True:
            try:
                conn, _ = server.accept()
            except OSError:
                return
            threading.Thread(
                target=_answer, args=(conn, handler), daemon=True).start()

    threading.Thread(target=run, daemon=True).start()
    return f"http://127.0.0.1:{port}", server


def _answer(conn, handler):
    try:
        request = b""
        while b"\r\n\r\n" not in request:
            block = conn.recv(4096)
            if not block:
                return
            request += block
        path = request.split(b" ")[1].decode("latin-1")
        result = handler(path)
        if callable(result):
            result(conn)
        elif result is not None:
            conn.sendall(result)
    except OSError:
        pass
    finally:
        try:
            conn.close()
        except OSError:
            pass


def test_header_drip_is_refused_within_the_total_bound():
    def drip(conn):
        # One header byte every 50 ms, forever: every byte is
        # honestly inside the 0.5 s inactivity window, so only a
        # total deadline can refuse this peer.
        while True:
            conn.sendall(b"X")
            time.sleep(0.05)

    url, server = _serve_raw(lambda path: drip)
    try:
        reader = Node("reader")
        started = time.monotonic()
        with pytest.raises(IntegrityError) as caught:
            reader.sync_from_url(url, timeout=0.5)
        elapsed = time.monotonic() - started
        # The bound at this timeout is 3 seconds.
        assert "headers" in str(caught.value)
        assert "total" in str(caught.value)
        assert elapsed < 15
        assert reader.records == {}
    finally:
        server.close()


def test_slow_but_honest_headers_sync_byte_for_byte():
    origin = Node("origin")
    record = origin.add_work(DATA, Identity.generate(), title="T")
    server, base = serve_in_thread(origin)
    try:
        import urllib.request
        with urllib.request.urlopen(base + "/catalog") as reply:
            catalog = reply.read()
        chunk_id = origin.manifests[record.work_id].chunk_ids[0]
        with urllib.request.urlopen(base + f"/chunk/{chunk_id}") as reply:
            chunk_payload = reply.read()
    finally:
        server.shutdown()

    bodies = {"/catalog": catalog, f"/chunk/{chunk_id}": chunk_payload}

    def slow(path):
        body = bodies.get(path)
        if body is None:
            return (b"HTTP/1.0 404 Not Found\r\n"
                    b"Content-Length: 0\r\n\r\n")

        def send(conn):
            head = (b"HTTP/1.0 200 OK\r\nContent-Type: "
                    b"application/json\r\n"
                    + f"Content-Length: {len(body)}\r\n\r\n".encode())
            # Headers in 8-byte pieces, 10 ms apart: slow, and
            # complete far inside the total bound.
            for at in range(0, len(head), 8):
                conn.sendall(head[at:at + 8])
                time.sleep(0.01)
            conn.sendall(body)

        return send

    url, raw = _serve_raw(slow)
    try:
        reader = Node("reader")
        report = reader.sync_from_url(url, timeout=2.0)
        assert report["works"] == 1
        assert reader.get_work(record.work_id) == DATA
    finally:
        raw.close()
