"""The first book click must not pay the extractors' compile
(0.40.12; hidden clients on 0.40.10, common F3).

The EPUB/PDF extractors load lazily on purpose -- importing
them at module load made every launch, even --version,
compile them first. But the lazy charge landed whole on the
first work page of a session (measured ~0.4 s of module
exec/marshal/regex-compile in one call on an idle machine,
1.6-1.9 s under load). Now the reader server warms the load
in a background thread when it starts serving, so launch and
home stay fast and the click is already paid for.

Run in a subprocess: the loaded flag is process-global, and
other tests in this process may have loaded the extractors
already.
"""

import subprocess
import sys
import textwrap

SCRIPT = textwrap.dedent("""
    import time
    import urllib.request

    from cypherlibrary import Identity, Node, serve_reader_in_thread
    from cypherlibrary import reader as reader_module

    # Importing the reader alone must NOT load the extractors:
    # that is the launch contract the lazy load exists for.
    assert reader_module._TEXT_EXTRACTORS_LOADED is False

    node = Node(name="warm-4012")
    record = node.add_work(
        b"plain text book", Identity.generate(), title="Livro",
        author="Ana", format="txt", license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        # The server warms the extractors by itself.
        deadline = time.time() + 20
        while time.time() < deadline:
            if reader_module._TEXT_EXTRACTORS_LOADED:
                break
            time.sleep(0.05)
        assert reader_module._TEXT_EXTRACTORS_LOADED, \\
            "the server never warmed the extractors"
        started = time.time()
        with urllib.request.urlopen(
                base + "/work/" + record.work_id, timeout=10) as r:
            body = r.read()
        elapsed = time.time() - started
        assert r.status == 200 and b"Livro" in body
        # Loose bound: the measured cold cost was ~0.4 s idle
        # and 1.6-1.9 s under load for the compile alone; a
        # warmed first page is a few milliseconds of work.
        assert elapsed < 1.0, f"first work page took {elapsed:.2f}s"
    finally:
        server.shutdown()
        server.server_close()
    print("WARM OK")
""")


def test_server_warms_extractors_before_first_book_click():
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT], capture_output=True,
        text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "WARM OK" in result.stdout
