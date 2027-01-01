"""Hidden-client fixes for 0.42.46 — the stocking's silences.

On 0.42.45 the hurried client measured the second process of a
double click waiting 6.33 s mute on the stocking lock, a plain
seed mute for 3.88 s, and the seed's result line English-only
("Starter commons published / already-current") while the
shelf's other summary lines speak Portuguese. Now: the CLI
seed prints its first line before any work and one progress
line per work, a stocking that has to wait on the lock says so
once (``wait_notice``), and the result is Portuguese.
"""

import threading

from cypherlibrary import Identity, Node, seed_starter
from cypherlibrary.cli import main as cli_main
from cypherlibrary.starter import _stocking_process_lock


def test_wait_notice_fires_once_while_lock_is_held(tmp_path):
    shelf = str(tmp_path / "shelf")
    identity = Identity.generate()
    holder = Node("holder", shelf)
    notices = []
    done = threading.Event()
    reports = {}

    def second():
        node = Node("second", shelf)
        reports["r"] = seed_starter(
            node, identity,
            wait_notice=lambda: notices.append(1))
        done.set()

    with _stocking_process_lock(holder):
        thread = threading.Thread(target=second)
        thread.start()
        assert not done.wait(timeout=5)
        assert notices == [1]
    thread.join(timeout=180)
    assert done.is_set()
    assert reports["r"]["collection_action"] == "published"
    assert reports["r"]["added"] == 49
    assert notices == [1]


def test_no_wait_notice_when_lock_is_free(tmp_path):
    shelf = str(tmp_path / "shelf")
    notices = []
    report = seed_starter(Node("only", shelf), Identity.generate(),
                          wait_notice=lambda: notices.append(1))
    assert report["added"] == 49
    assert notices == []


def test_cli_seed_speaks_portuguese_from_the_first_line(tmp_path,
                                                        capsys):
    data = str(tmp_path / "shelf")
    assert cli_main(["--data", data, "commons", "seed"]) == 0
    out = capsys.readouterr().out
    lines = [line for line in out.splitlines() if line.strip()]
    assert lines[0] == "Abastecendo a prateleira com o acervo inicial…"
    assert "Abastecendo: 49 de 49" in out
    assert "Acervo inicial publicado: 49 obra(s)" in out
    assert "49 adicionada(s), 0 já estavam aqui" in out
    assert "Starter commons" not in out
    assert cli_main(["--data", data, "commons", "seed"]) == 0
    out = capsys.readouterr().out
    assert "Acervo inicial já estava atual" in out
    assert "0 adicionada(s), 49 já estavam aqui" in out
