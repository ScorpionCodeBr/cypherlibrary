"""Selective per-command loading (0.42.0): a command pays the
import cost only for the modules it uses.

Inside the .pyz every imported module is a zip read, so the old
load-everything startup made even ``--help`` and ``list`` pay for
port mapping, relays, rendezvous and hole punching. These tests
count the project's own modules a fresh interpreter ends up with,
per command — a deterministic measure, not a wall-clock one.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

_PROBE = """
import sys
sys.argv = ["cypherlibrary", "--data", {data!r}] + {args!r}
from cypherlibrary import cli
try:
    cli.main(sys.argv[1:])
except SystemExit:
    pass
mods = sorted(m for m in sys.modules if m.startswith("cypherlibrary."))
print("MODULES-MARKER")
print(len(mods))
print("\\n".join(mods))
"""


def _modules_for(tmp_path, *args):
    code = _PROBE.format(data=str(tmp_path / "shelf"), args=list(args))
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, cwd=ROOT, timeout=120,
    )
    assert result.returncode == 0, result.stderr
    lines = result.stdout.split("MODULES-MARKER\n", 1)[1].strip().splitlines()
    return int(lines[0]), lines[1:]


def test_help_loads_almost_nothing(tmp_path):
    count, mods = _modules_for(tmp_path, "--help")
    assert count <= 8, mods
    for heavy in ("node", "drill", "portmap", "relay", "rendezvous",
                  "holepunch", "reader", "classics", "commons"):
        assert f"cypherlibrary.{heavy}" not in mods


def test_list_skips_the_exotic_modules(tmp_path):
    count, mods = _modules_for(tmp_path, "list")
    assert "cypherlibrary.node" in mods  # a shelf command pays for the shelf
    for heavy in ("portmap", "relay", "rendezvous", "holepunch",
                  "punchtransport", "drill", "classics", "commons",
                  "bulk", "fetchlist", "backup", "release_check"):
        assert f"cypherlibrary.{heavy}" not in mods


def test_doctor_does_not_open_a_shelf(tmp_path):
    count, mods = _modules_for(tmp_path, "doctor")
    assert "cypherlibrary.doctor" in mods
    assert "cypherlibrary.node" not in mods


def test_unknown_drill_scenario_is_a_clean_refusal(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "cypherlibrary.cli",
         "--data", str(tmp_path / "shelf"), "drill", "cenario-errado"],
        capture_output=True, text=True, cwd=ROOT, timeout=120,
    )
    assert result.returncode == 2
    assert "Traceback" not in result.stderr
    assert "mass-node-loss" in result.stderr  # the known names are named


def test_every_command_still_answers(tmp_path):
    # The selective map must never strand a command without the
    # names its handler uses: a spread of commands, each in a fresh
    # interpreter, each answering without a NameError/traceback.
    shelf = str(tmp_path / "shelf")
    for args in (["list"], ["stats"], ["search", "machado"],
                 ["peers"], ["health"], ["policy", "show"],
                 ["trust", "list"], ["key", "status"],
                 ["collection", "list"], ["pledge", "list"],
                 ["holders", "list"], ["reputation", "list"]):
        result = subprocess.run(
            [sys.executable, "-m", "cypherlibrary.cli",
             "--data", shelf] + args,
            capture_output=True, text=True, cwd=ROOT, timeout=120,
        )
        assert "Traceback" not in result.stderr, (args, result.stderr)
        assert "NameError" not in result.stderr, (args, result.stderr)


def test_ctrl_c_is_a_sentence_not_a_traceback(monkeypatch, capsys):
    from cypherlibrary import cli

    def interrupted(argv=None):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "_main_impl", interrupted)
    assert cli.main(["list"]) == 130
    err = capsys.readouterr().err
    assert "Interrompido por você (Ctrl-C)" in err
    assert "Traceback" not in err
