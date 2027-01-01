"""Hidden-client fixes for 0.42.44 — hurried F2 on 0.42.41.

A double click on the starter stocking arrived as two processes:
each loaded the empty shelf, each signed its own starter series,
and the last save silently discarded the other's series (two
jobs, up to twice the wait, half the signed work gone with no
word in either output; no corruption — 49/49 and a clean doctor).
Stocking now takes a cross-process lock on the shelf: the second
stocking waits for the first, reloads the shelf, and reports the
finished work as already here instead of signing a second series.
"""

import subprocess
import sys
import threading

from cypherlibrary import Identity, Node, seed_starter


def test_two_nodes_one_shelf_seed_is_one_job(tmp_path):
    shelf = str(tmp_path / "shelf")
    identity = Identity.generate()
    # Both shelves load the empty state BEFORE either seeds: that
    # stale snapshot is exactly what the two processes raced with.
    first, second = Node("a", shelf), Node("b", shelf)
    reports, errors = {}, {}

    def run(name, node):
        try:
            reports[name] = seed_starter(node, identity)
        except Exception as error:  # pragma: no cover - failure path
            errors[name] = error

    threads = [threading.Thread(target=run, args=("a", first)),
               threading.Thread(target=run, args=("b", second))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=180)
    assert not errors
    assert reports["a"]["collection_id"] == reports["b"]["collection_id"]
    actions = sorted(r["collection_action"] for r in reports.values())
    assert actions == ["already-current", "published"]
    added = sorted(r["added"] for r in reports.values())
    assert added == [0, 49]
    check = Node("check", shelf)
    assert len(check.records) == 49
    current = check.current_collections()
    assert len(current) == 1
    assert len({c.series for c in check.collections.values()}) == 1


def test_cli_double_seed_is_one_job(tmp_path):
    shelf = str(tmp_path / "shelf")
    cmd = [sys.executable, "-m", "cypherlibrary", "--data", shelf,
           "commons", "seed"]
    procs = [subprocess.Popen(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)
             for _ in range(2)]
    outputs = [p.communicate(timeout=300)[0] for p in procs]
    assert [p.returncode for p in procs] == [0, 0]
    assert sum("Starter commons published" in out for out in outputs) == 1
    assert sum("already-current" in out for out in outputs) == 1
    check = Node("check", shelf)
    assert len(check.records) == 49
    assert len({c.series for c in check.collections.values()}) == 1
