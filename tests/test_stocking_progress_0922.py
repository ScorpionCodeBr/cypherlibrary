"""The first stocking shows real work, and closing LIV mid-way
is admitted and resumable (hidden clients 2026-12-18, ALTA1).

Reproduced against 0.21.0 before this change, fresh shelf over
HTTP: the waiting page carried no count and no ``<progress>``,
its refresh was one blocking GET that answered nothing for the
whole stocking (12.9 s on a loaded VM; 4-76 s across the hidden
clients' cycles, "a minute or more" by the page's own words), and
dying at the third work left zero records on disk -- one save for
the whole stocking meant reopening showed an empty shelf and the
first-run text, as if nothing had ever happened.

Now the consented step starts the work in the background and the
page becomes a state page: the real count of works ready out of
the real planned total, the work being done now, a proportional
bar, the elapsed time, no estimate, and explicit permission to
use the rest of LIV (the shelf and the showcase carry the way
back). Each work is saved as soon as it is ready, and a small
local marker written before the first change says a stocking
began; reopening after an interruption admits it with the real
held count and offers to continue, never a pretend first run.
Finishing clears the marker. The first opening of a big book and
the full-text search still wait without a count -- named limits,
not claimed here.
"""

import http.client
import json
import re
import threading
import time
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.reader import Reader
from cypherlibrary.starter import seed_starter


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _request(base, method, path, fields=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=60)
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


def _refresh(page):
    match = re.search(
        r'<meta http-equiv="refresh" content="([0-9]+); url=([^"]+)">',
        page)
    return int(match.group(1)), match.group(2)


def _until(base, path, want, tries=100):
    """Poll a state page the way its own refresh would."""
    answer = None
    for _ in range(tries):
        answer = _request(base, "GET", path)
        if want(answer):
            return answer
        time.sleep(0.05)
    return answer


def _dying_seed(node, identity, at=3, seen=None):
    real_add = node.add_work
    calls = []

    def failing(*args, **kwargs):
        calls.append(1)
        if len(calls) == at:
            raise ValueError("the program was closed here")
        return real_add(*args, **kwargs)

    node.add_work = failing
    try:
        with pytest.raises(ValueError):
            seed_starter(
                node, identity, respect_declined=True,
                progress=(lambda *a: seen.append(a))
                if seen is not None else None)
    finally:
        node.add_work = real_add


def test_stocking_counts_real_works_saves_each_and_resumes(tmp_path):
    from cypherlibrary.starter import (_starter_works,
                                       interrupted_stocking)
    total = len(_starter_works())
    path = tmp_path / "shelf"
    node = Node(path=path, name="progress-resume")
    identity = Identity.generate()
    seen = []
    _dying_seed(node, identity, at=3, seen=seen)

    # The count was real all along: works done out of the planned
    # total, each named as it was being done, never past the end.
    assert seen[0][0] == 0 and seen[0][1] == total and seen[0][2]
    assert [done for done, _, _ in seen] == sorted(
        done for done, _, _ in seen)
    assert all(t == total for _, t, _ in seen)

    # Closing the program at the third work kept the first two on
    # disk -- each work saved as soon as it was ready -- and the
    # marker admits exactly that, counted from the shelf itself.
    again = Node(path=path, name="progress-resume")
    assert interrupted_stocking(again) == (2, total)
    held = [w for w in _starter_works() if again.has_work(w.work_id)]
    assert len(held) == 2

    # Continuing finishes the same stocking (the two kept works
    # are verified, not redone from nothing) and clears the marker.
    report = seed_starter(again, identity, respect_declined=True)
    assert report["already"] == 2
    assert report["added"] == total - 2
    assert interrupted_stocking(again) is None
    assert not (path / "stocking.json").exists()

    # A stale marker over a complete shelf is cleared by the
    # no-op stocking itself, not left to accuse a finished shelf.
    (path / "stocking.json").write_text(json.dumps(
        {"works": [w.work_id for w in _starter_works()]}),
        encoding="utf-8")
    seed_starter(again, identity, respect_declined=True)
    assert interrupted_stocking(again) is None


def test_a_removed_work_is_not_in_the_denominator(tmp_path):
    from cypherlibrary.starter import (_starter_works,
                                       interrupted_stocking)
    works = _starter_works()
    node = Node(path=tmp_path / "shelf", name="progress-declined")
    node.declined.add(works[-1].work_id)
    seen = []
    _dying_seed(node, Identity.generate(), at=1, seen=seen)
    # The reader removed one; the count never promises it back.
    assert seen and all(t == len(works) - 1 for _, t, _ in seen)
    assert interrupted_stocking(node) == (0, len(works) - 1)


def test_a_corrupt_or_hostile_marker_is_no_banner_and_no_crash(tmp_path):
    from cypherlibrary.starter import interrupted_stocking
    path = tmp_path / "shelf"
    node = Node(path=path, name="progress-marker")
    path.mkdir(parents=True, exist_ok=True)
    for payload in ("not json", "[]", '{"works": "x"}',
                    '{"works": [1, null, ""]}',
                    json.dumps({"works": ["cl1-" + "a" * 64] * 5000}),
                    '{"works": ["../../etc/passwd"]}'):
        (path / "stocking.json").write_text(payload, encoding="utf-8")
        assert interrupted_stocking(node) is None
        assert "interrompido" not in Reader(node).vitrine_page().decode()
    # An in-memory shelf has no marker to read at all.
    assert interrupted_stocking(Node(name="progress-memory")) is None


def test_reopening_admits_the_interruption_never_a_first_run(tmp_path):
    from cypherlibrary.starter import _starter_works
    total = len(_starter_works())
    path = tmp_path / "shelf"
    _dying_seed(Node(path=path, name="progress-reopen"),
                Identity.generate(), at=3)
    reader = Reader(Node(path=path, name="progress-reopen"))
    for page in (reader.vitrine_page().decode(),
                 reader.home().decode()):
        assert "foi interrompido" in page
        assert f"2 de {total} obras" in page
        assert "Continuar de onde parou" in page
        assert 'action="/starter-works"' in page
        # Never the pretend first run over work already done.
        assert "esperado na primeira vez" not in page


def test_the_state_page_counts_lets_you_live_and_lands(tmp_path,
                                                        monkeypatch):
    release = threading.Event()

    def slow(self, progress=None):
        progress(12, 41, "Dom Casmurro")
        assert release.wait(30)
        return {"skipped_removed": 0}

    monkeypatch.setattr(Reader, "seed_starter_works", slow)
    node = Node(path=tmp_path / "shelf", name="progress-http")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        status, _, waiting = _request(base, "POST", "/starter-works",
                                      {"token": _token(home)})
        assert status == 200
        _, step = _refresh(waiting)

        # Claiming the step starts the work and answers at once
        # with state, not after the whole stocking: the real
        # count, the work now, a proportional bar, a page that
        # updates itself, and permission to use the rest of LIV.
        status, _, page = _until(base, step,
                                 lambda a: "12 de 41" in a[2])
        assert status == 200
        assert "12 de 41 obras prontas" in page
        assert "Agora: Dom Casmurro" in page
        assert '<progress value="12" max="41">' in page
        seconds, again = _refresh(page)
        # Slow enough to read and act between reloads, never the
        # two seconds that restarted a screen reader (hidden
        # clients, 2026-12-18), and no longer the fifteen that
        # hid a whole 6-9 second stocking behind a frozen page
        # (hidden clients, 2026-12-24); the manual page is pinned
        # in test_reading_headings_and_waiting_1032.
        assert seconds == 5 and again == step
        assert "você pode usar o resto do liv" in page.lower()
        assert "Nenhuma estimativa" in page
        assert "<script" not in page
        # The count itself takes the focus on each reload (hidden
        # clients, 2026-12-18), so the strip carries its anchor.
        strip = page.split('id="estado" tabindex="-1" autofocus>')[1] \
            .split("</p>")[0]
        assert "%" not in strip  # a count, never an invented percent

        # The rest of LIV really answers meanwhile, and carries
        # the count and the way back to the state page.
        for path in ("/", "/shelf", "/help"):
            status, _, other = _request(base, "GET", path)
            assert status == 200
        _, _, shelf = _request(base, "GET", "/shelf")
        assert "12 de 41" in shelf and f'href="{step}"' in shelf

        # Closing the tab changed nothing: releasing the work and
        # coming back lands exactly where the blocking GET landed.
        release.set()
        status, headers, _ = _until(base, step,
                                    lambda a: a[0] == 303)
        assert headers["Location"] == "/shelf?starter=1"
        # The result is claimed once; a replay stocks nothing.
        status, _, gone = _request(base, "GET", step)
        assert status == 400 and "Este passo não vale mais" in gone
    finally:
        release.set()
        server.shutdown()
        server.server_close()


def test_elapsed_time_is_said_and_no_estimate_invented(monkeypatch):
    release = threading.Event()

    def slow(self, progress=None):
        progress(3, 41, "Iracema")
        assert release.wait(30)
        return {"skipped_removed": 0}

    monkeypatch.setattr(Reader, "seed_starter_works", slow)
    reader = Reader(Node(name="progress-elapsed"))
    page = reader.stocking_page("starter").decode()
    _, step = _refresh(page)
    name = step.removeprefix("/stocking/")
    try:
        reader.stocking_status(name)  # claims and starts
        for _ in range(100):
            job = reader._stocking_jobs[name]
            if job.get("total"):
                break
            time.sleep(0.02)
        job["started"] -= 40
        state = reader.stocking_status(name)[1].decode()
        assert "há 40 segundos" in state
        assert "Nenhuma estimativa" in state
    finally:
        release.set()


def test_a_bug_in_the_background_is_a_plain_answer_not_a_stuck_page(
        monkeypatch):
    def broken(self, progress=None):
        raise RuntimeError("secret internals /home/someone")

    monkeypatch.setattr(Reader, "seed_starter_works", broken)
    server, base = serve_reader_in_thread(Node(name="progress-bug"))
    try:
        _, _, home = _request(base, "GET", "/")
        _, _, waiting = _request(base, "POST", "/starter-works",
                                 {"token": _token(home)})
        _, step = _refresh(waiting)
        status, _, page = _until(base, step, lambda a: a[0] != 200)
        assert status == 500
        assert "secret internals" not in page
        assert "Traceback" not in page
    finally:
        server.shutdown()
        server.server_close()
