"""Slow-loris: a request head now has a total deadline.

Reproduced before the fix (hidden clients on 0.42.33, re-measured
on 0.42.44): the socket timeout bounded inactivity only, so a
client trickling one byte every few seconds reset the window
forever -- a 12 s trickle still held the reader's only slot
while a complete request was refused 503, and the earlier
measurement kept a connection alive past 150 s.  The head (request
line + headers) must now complete within a total bound however
its bytes are spaced; a completed head, keep-alive reuse, and a
slow-but-complete head inside the bound are untouched.
"""

import http.client
import socket
import threading
import time

from cypherlibrary import Node
from cypherlibrary.httpserver import REQUEST_HEAD_TOTAL_SECONDS
from cypherlibrary.reader import make_reader_server
from cypherlibrary.relay import Relay, make_relay_server


def serve(server, head_total=0.6):
    server.head_total_seconds = head_total
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server.server_address[1]


def trickle_until_cut(port, budget=6.0):
    """Send one byte every 0.1 s (far inside the 60 s inactivity
    timeout); return the elapsed time when the server cuts the
    connection, or None if it never does within ``budget``."""
    sock = socket.create_connection(("127.0.0.1", port), timeout=5)
    sock.settimeout(0.1)
    start = time.monotonic()
    payload = b"GET / HTTP/1.1\r\nHost: x\r\nX-Pad: " + b"a" * 4096
    sent = 0
    try:
        while time.monotonic() - start < budget:
            try:
                sock.sendall(payload[sent:sent + 1])
                sent += 1
            except OSError:
                return time.monotonic() - start
            try:
                if sock.recv(4096) == b"":
                    return time.monotonic() - start
            except (socket.timeout, TimeoutError):
                pass
            time.sleep(0.1)
        return None
    finally:
        sock.close()


def test_trickling_head_loses_the_reader_slot():
    server = make_reader_server(Node("shelf"), "127.0.0.1", 0,
                                max_concurrent_requests=1)
    port = serve(server)
    try:
        cut = trickle_until_cut(port)
        assert cut is not None, "trickling head was never cut"
        assert cut < 4.0
        # The slot is free again: a complete request is answered.
        deadline = time.monotonic() + 5
        while True:
            conn = http.client.HTTPConnection("127.0.0.1", port,
                                              timeout=5)
            conn.request("GET", "/")
            response = conn.getresponse()
            response.read()
            conn.close()
            if response.status == 200:
                break
            assert time.monotonic() < deadline, response.status
            time.sleep(0.05)
    finally:
        server.shutdown()
        server.server_close()


def test_trickling_head_loses_the_shelf_slot():
    server = Node("shelf").make_server(
        "127.0.0.1", 0, rate_limiter=False, max_concurrent_requests=1)
    port = serve(server)
    try:
        assert trickle_until_cut(port) is not None
    finally:
        server.shutdown()
        server.server_close()


def test_trickling_head_loses_the_relay_slot():
    server = make_relay_server(Relay("token"), "127.0.0.1", 0)
    port = serve(server)
    try:
        assert trickle_until_cut(port) is not None
    finally:
        server.shutdown()
        server.server_close()


def test_slow_but_complete_head_inside_the_bound_is_served():
    server = make_reader_server(Node("shelf"), "127.0.0.1", 0)
    port = serve(server, head_total=3.0)
    try:
        with socket.create_connection(("127.0.0.1", port),
                                      timeout=5) as sock:
            for piece in (b"GET / HTTP/1.1\r\n",
                          b"Host: 127.0.0.1\r\n", b"\r\n"):
                sock.sendall(piece)
                time.sleep(0.2)
            answer = sock.recv(4096)
        assert answer.startswith(b"HTTP/1.1 200") or \
            answer.startswith(b"HTTP/1.0 200"), answer[:80]
    finally:
        server.shutdown()
        server.server_close()


def test_keep_alive_second_request_on_one_connection_is_served():
    server = make_reader_server(Node("shelf"), "127.0.0.1", 0)
    port = serve(server, head_total=3.0)
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        for _ in range(2):
            conn.request("GET", "/")
            response = conn.getresponse()
            assert response.status == 200
            response.read()
        conn.close()
    finally:
        server.shutdown()
        server.server_close()


def test_the_default_head_total_is_fifteen_seconds():
    # Was a full minute until the 0.42.49 technical hidden client
    # measured a trickling head still uncut at 40 s on both the
    # reader and the shelf server and named 10-15 s as the honest
    # bound for a head a browser or peer sends at once.
    assert REQUEST_HEAD_TOTAL_SECONDS == 15
