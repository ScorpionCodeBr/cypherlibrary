"""Bounded HTTP serving shared by the shelf, reader, and relay.

All three servers are ``ThreadingHTTPServer`` subclasses in spirit,
and the stock class has two holes a reachable shelf cannot afford:

* **The thread cap was checked too late.**  Each handler acquired
  its concurrency slot inside ``do_GET``/``do_POST`` — after the
  request line and headers were parsed.  A client that connects and
  sends a partial request (slow-loris) therefore held a thread
  *outside* the cap, and with no socket timeout it held it forever:
  forty half-open requests against a cap of four meant forty pinned
  threads, unbounded as the attacker cares to open sockets.  The
  shelf and reader handlers also had no timeout at all, so a client
  that stopped reading a large catalog pinned its slot the same way.
* **The TLS handshake ran in the accept loop.**  Wrapping the
  listening socket the obvious way makes ``accept()`` perform each
  handshake before returning, so one raw connection that never
  speaks TLS blocks every later peer — a single idle socket took an
  HTTPS shelf (or relay) completely offline.

:class:`BoundedThreadingHTTPServer` closes both: a connection slot
is taken in ``process_request``, before any thread exists, excess
connections are refused immediately (a plain-HTTP ``503`` with
``Retry-After``; an HTTPS connection is simply closed, because
answering it would mean handshaking with a stranger in the accept
loop), the handshake is deferred to the handler thread under the
same inactivity timeout as the request itself, and connection
errors (broken pipes, resets, failed handshakes, timeouts) end the
handler quietly instead of printing a traceback per hostile socket.

Honest limits: the cap bounds threads, not bandwidth — a flood can
still fill every slot for one timeout window and honest peers get
``503``/closed connections until it passes; the listen backlog is
finite, so a SYN flood is the operating system's problem, as with
any server.  The inactivity timeout alone was not enough: a
client trickling one byte just inside each window kept a slot
for as long as it cared to (measured past 150 s, and in this
round a 12 s trickle still held the reader's only slot while a
complete request got a 503).  :class:`HeadDeadline` therefore
adds a *total* deadline for the request head (request line plus
headers): however the bytes are spaced, a head that is not
complete within ``REQUEST_HEAD_TOTAL_SECONDS`` loses the
connection.  Honest limit: the total deadline covers the head;
a body that keeps moving inside the inactivity window, and a
response the client keeps reading, are still bounded only by
inactivity and the handlers' own size caps.
"""

from __future__ import annotations

import json
import socket
import ssl
import sys
import threading
import time
import traceback
from http.server import ThreadingHTTPServer
from pathlib import Path

# Socket inactivity bound per handler: a client that stops sending
# mid-headers or mid-body, or stops reading mid-response, loses its
# thread instead of holding it forever.  Long-polls and peer waits
# are not socket operations, so this does not cut them short.
HANDLER_TIMEOUT_SECONDS = 60

# Total bound for one request head (request line + headers),
# however slowly its bytes arrive.  A real head is a few hundred
# bytes a browser or a peer sends at once; fifteen seconds of
# total elapsed time is generous for that, and unlike the
# inactivity timeout it cannot be reset by trickling one byte
# per window.  The bound was a full minute until hidden clients
# on 0.42.49 measured a one-byte-per-second trickle still holding
# reader and shelf connections at 40 s and asked for a cut at
# 10-15 s: a head that needs longer than this is not a browser
# or a peer, it is a held slot.  A server may override it per
# instance with a ``head_total_seconds`` attribute (the tests
# do, to keep the trickle fast).
REQUEST_HEAD_TOTAL_SECONDS = 15

# How long refusing an excess plain-HTTP connection may take.  The
# refusal is one small send in the accept loop; a client that will
# not read it must not stall accepting for everyone else.
_REFUSAL_TIMEOUT_SECONDS = 2


def display_url(host: str, port: int, scheme: str = "http") -> str:
    """The address to show a person for a server bound to ``host``.

    A wildcard bind (``0.0.0.0``/``::``/empty) is reached locally
    through loopback, so that is what the shown address says; an
    IPv6 literal needs brackets in a URL.  Every startup line and
    port-in-use hint goes through here so the address a person is
    told to open is always one that works from this machine.
    """
    shown = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
    if ":" in shown and not shown.startswith("["):
        shown = f"[{shown}]"
    return f"{scheme}://{shown}:{port}"


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """Threading HTTP server with a real connection cap.

    ``max_connections`` bounds simultaneous handler threads *and*
    the connections feeding them — partial requests and TLS
    handshakes included.  ``tls_context`` wraps the listening
    socket with the handshake deferred to each handler thread.
    ``busy_error`` is the ``error`` string in the plain-HTTP 503 an
    excess connection receives.
    """

    daemon_threads = True
    # Stock backlog is 5, small enough that an honest burst (a sync
    # opening its next chunk while peers arrive) drops SYNs.  The
    # connection cap, not the backlog, is the resource bound.
    request_queue_size = 128

    def __init__(self, server_address, handler_class,
                 max_connections: int = 32,
                 tls_context: ssl.SSLContext | None = None,
                 busy_error: str = "busy"):
        if isinstance(max_connections, bool) \
                or not isinstance(max_connections, int) \
                or max_connections < 1:
            raise ValueError("max_connections must be at least 1")
        self._slots = threading.BoundedSemaphore(max_connections)
        self._busy_error = busy_error
        super().__init__(server_address, handler_class)
        if tls_context is not None:
            # do_handshake_on_connect=False is the point: accept()
            # must return immediately and let the handler thread
            # handshake under a timeout (see finish_request).
            self.socket = tls_context.wrap_socket(
                self.socket, server_side=True,
                do_handshake_on_connect=False)

    def process_request(self, request, client_address):
        if not self._slots.acquire(blocking=False):
            self._refuse(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()

    def finish_request(self, request, client_address):
        if isinstance(request, ssl.SSLSocket):
            request.settimeout(HANDLER_TIMEOUT_SECONDS)
            request.do_handshake()
        super().finish_request(request, client_address)

    def _refuse(self, request):
        try:
            if not isinstance(request, ssl.SSLSocket):
                body = json.dumps({
                    "error": self._busy_error,
                    "retry_after_seconds": 1,
                }).encode("utf-8")
                request.settimeout(_REFUSAL_TIMEOUT_SECONDS)
                request.sendall(
                    b"HTTP/1.1 503 Service Unavailable\r\n"
                    b"Content-Type: application/json\r\n"
                    b"Retry-After: 1\r\n"
                    b"Connection: close\r\n"
                    b"Content-Length: " + str(len(body)).encode()
                    + b"\r\n\r\n" + body)
        except OSError:
            pass
        finally:
            self.shutdown_request(request)

    def handle_error(self, request, client_address):
        # A client vanishing mid-request, mid-response, or
        # mid-handshake is routine hostile weather, not a bug:
        # end quietly instead of a traceback per socket.  Real
        # handler bugs still surface through the default handler.
        import sys
        error = sys.exc_info()[1]
        if isinstance(error, (OSError, ssl.SSLError)):
            return
        super().handle_error(request, client_address)


# The client going away, in its several spellings. Deliberately
# not all of OSError: a disk that refuses a save is an OSError too,
# and the person who asked deserves a 500, not a cut connection.
_CLIENT_GONE = (BrokenPipeError, ConnectionResetError,
                ConnectionAbortedError, TimeoutError, ssl.SSLError)


class HeadDeadline:
    """Handler mixin: a request head has a total deadline.

    The socket timeout bounds *inactivity* only, and a blocked
    ``readline`` happily spends it one recv at a time: a client
    sending one byte every few seconds resets the window forever
    and holds its connection slot (and thread) for as long as it
    likes -- the classic slow-loris shape, reproduced against
    the reader before this mixin.  The mixin arms a watchdog
    thread per connection at the start of each request: if
    ``parse_request`` has not returned within the total bound,
    the watchdog shuts the socket down, the blocked read sees
    end-of-stream, and the handler unwinds and frees the slot.
    A completed head disarms the watchdog until the next request
    on the same connection (keep-alive), and the watchdog exits
    when the connection closes, so it costs one sleeping daemon
    thread per live connection and nothing per request.
    """

    def setup(self):
        super().setup()
        self._head_deadline = None
        self._head_complete = True
        self._connection_closed = False
        self._head_watchdog = threading.Thread(
            target=self._watch_head_deadline,
            name="liv-head-deadline", daemon=True)
        self._head_watchdog.start()

    def _head_total_seconds(self) -> float:
        server = getattr(self, "server", None)
        for candidate in (getattr(server, "head_total_seconds", None),
                          getattr(self, "head_total_seconds", None)):
            if isinstance(candidate, (int, float)) \
                    and not isinstance(candidate, bool) \
                    and candidate > 0:
                return float(candidate)
        return float(REQUEST_HEAD_TOTAL_SECONDS)

    def _watch_head_deadline(self):
        while not self._connection_closed:
            if self._head_complete or self._head_deadline is None:
                time.sleep(0.05)
                continue
            remaining = self._head_deadline - time.monotonic()
            if remaining > 0:
                time.sleep(min(0.05, remaining))
                continue
            # The head never completed in total time: cut the
            # connection.  The blocked read returns end-of-stream
            # and the handler closes quietly, freeing the slot.
            self._head_complete = True
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def handle_one_request(self):
        self._head_deadline = \
            time.monotonic() + self._head_total_seconds()
        self._head_complete = False
        try:
            super().handle_one_request()
        finally:
            self._head_complete = True

    def parse_request(self):
        try:
            return super().parse_request()
        finally:
            self._head_complete = True

    def handle(self):
        try:
            super().handle()
        finally:
            self._connection_closed = True


class CleanFailure(HeadDeadline):
    """Handler mixin: a bug answers 500, it never cuts the wire.

    Mix in before ``BaseHTTPRequestHandler`` and run the real work
    through :meth:`run_guarded`, naming what a clean 500 looks like
    for that server (a plain-language page for the reader, short
    JSON for peers). Before this, any unexpected exception in a
    handler -- reproduced with a catalog listing racing a sync, and
    with malformed requests a parser choked on -- escaped
    ``do_GET``, the socket closed mid-conversation, and the browser
    or peer got no answer at all: indistinguishable from the shelf
    dying, and impossible to report usefully.

    Three endings, kept apart:

    * the client vanished or stalled past the timeout -- close
      quietly; answering a broken pipe only raises again;
    * the response already started (headers flushed) -- close
      cleanly without a second response spliced into the first;
      the declared Content-Length will not be met, which clients
      already treat as a truncated answer;
    * anything else, before any bytes left -- drop whatever headers
      were buffered and send the server's 500. The exception is
      named on this machine's stderr (the operator's to see) and
      never in the response: no traceback, no paths, no internals
      for whoever asked.
    """

    _headers_flushed = False

    def version_string(self):
        # The stock banner names the library and the exact Python
        # ("BaseHTTP/0.6 Python/3.12.3") on every answer, refusals
        # included -- internals nobody asking needs, and a version
        # to aim at.  LIV is the whole truth a client can use.
        return "LIV"

    def end_headers(self):
        self._headers_flushed = True
        super().end_headers()

    # A handler bug must leave a durable trace, not only a line
    # on stderr: the windowed launcher has no stderr a user can
    # read, so a persistent 500 once stayed undiagnosable for a
    # whole session -- every trace of the exception died with
    # the terminal that never existed (hidden clients,
    # 2026-12-24). The server may carry ``error_log_path`` (the
    # reader points it at ``reader-errors.log`` in the shelf
    # folder); the entry is the time, the request, and the full
    # traceback, appended under a size cap so a failing page
    # retried forever cannot fill the disk. Recording never
    # raises: a log that cannot be written changes nothing
    # about the answer.
    _ERROR_LOG_CAP = 1_000_000

    def _record_handler_error(self, error: Exception) -> bool:
        # Returns whether the entry was actually written, and
        # remembers it on the handler: the 500 page must never
        # claim a record that does not exist (hidden clients,
        # 2026-12-24: with the log already over its cap, nothing
        # was written and the page still said it had been).
        self._error_recorded = False
        try:
            server = getattr(self, "server", None)
            path = getattr(server, "error_log_path", None)
        except Exception:
            return False
        if not path:
            return False
        try:
            target = Path(path)
            if target.exists() and \
                    target.stat().st_size > self._ERROR_LOG_CAP:
                return False
            entry = (
                f"\n=== {time.strftime('%Y-%m-%dT%H:%M:%S%z')} "
                f"{getattr(self, 'command', '?')} "
                f"{str(getattr(self, 'path', ''))[:200]}\n"
                + "".join(traceback.format_exception(
                    type(error), error, error.__traceback__)))
            with target.open("a", encoding="utf-8") as handle:
                handle.write(entry)
            self._error_recorded = True
            return True
        except Exception:
            return False

    def run_guarded(self, work, send_500):
        self._headers_flushed = False  # per request, keep-alive too
        try:
            work()
        except _CLIENT_GONE:
            self.close_connection = True
        except Exception as error:  # a bug: answer, never cut
            print(f"handler failed on {getattr(self, 'command', '?')} "
                  f"{str(getattr(self, 'path', ''))[:120]}: "
                  f"{type(error).__name__}: {error}"[:300],
                  file=sys.stderr, flush=True)
            self._record_handler_error(error)
            self.close_connection = True
            if self._headers_flushed:
                return
            # Headers buffered but never flushed belong to the
            # answer that failed; the 500 starts from nothing.
            self._headers_buffer = []
            try:
                send_500()
            except _CLIENT_GONE:
                pass
