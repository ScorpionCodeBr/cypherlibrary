"""Hidden-client fixes for 0.42.49 -- the seed counts its Ctrl-C,
and the reader says it is opening.

On 0.42.48 the hidden clients measured: (MEDIA, common and
hurried) Ctrl-C on the starter seed, interrupted with 18 of 49
works ready, printed only the generic interruption line -- no
numbers -- although the full-text search on the same version
already said "13 de 49; faltam 36"; (MEDIA, hurried) starting
the reader took 3.44-5.01 s with the banner only at ~1.95 s, so
the first seconds were silence that read as a hang.

Two fixes:

* the CLI seed handler tracks the last progress count and, on
  KeyboardInterrupt, states ready/total/remaining in Portuguese
  and returns 130, like the search interrupt does;
* ``read`` prints "Abrindo o leitor..." (flushed) before the
  shelf is loaded, so the wait has a first line from the start.
"""

import pytest

import cypherlibrary.cli as cli_module
import cypherlibrary.starter as starter_module
from cypherlibrary.cli import main as cli_main

_REAL_SEED = starter_module.seed_starter


@pytest.fixture(autouse=True)
def _restore_cli_seed_cache():
    # The CLI loads ``seed_starter`` lazily and caches the binding
    # in its own globals, so a monkeypatched fake would otherwise
    # leak into later tests in the same process. Put the real one
    # back after every test here.
    yield
    if "seed_starter" in cli_module.__dict__:
        cli_module.seed_starter = _REAL_SEED


def _patch_seed(monkeypatch, fake):
    monkeypatch.setattr(starter_module, "seed_starter", fake)
    monkeypatch.setattr(cli_module, "seed_starter", fake,
                        raising=False)


def test_seed_interrupt_states_ready_total_and_remaining(
        tmp_path, capsys, monkeypatch):
    data = str(tmp_path / "shelf")

    def fake_seed(node, identity, progress=None, wait_notice=None):
        progress(18, 49, "Livro dezoito")
        raise KeyboardInterrupt

    _patch_seed(monkeypatch, fake_seed)
    assert cli_main(["--data", data, "commons", "seed"]) == 130
    err = capsys.readouterr().err
    assert "prontas e guardadas 18 de 49" in err
    assert "faltam 31" in err
    assert "continua de onde parou" in err


def test_seed_interrupt_before_first_work_says_so(
        tmp_path, capsys, monkeypatch):
    # Superseded in 0.42.50: before the first work the interrupt
    # now states the numbers too (0 of the starter set, all of
    # them remaining) -- see test_clients_04250_fixes.py.  This
    # test keeps the 130 and the continue-from-here promise.
    data = str(tmp_path / "shelf")

    def fake_seed(node, identity, progress=None, wait_notice=None):
        raise KeyboardInterrupt

    _patch_seed(monkeypatch, fake_seed)
    assert cli_main(["--data", data, "commons", "seed"]) == 130
    err = capsys.readouterr().err
    assert "guardadas 0 de " in err
    assert "continua de onde parou" in err


def test_read_says_it_is_opening_before_the_shelf_loads(
        tmp_path, capsys, monkeypatch):
    data = str(tmp_path / "shelf")
    order = []

    def fake_serve(node, host, port, **kwargs):
        order.append("serve")

    monkeypatch.setattr(cli_module, "serve_reader", fake_serve)
    assert cli_main(["--data", data, "read"]) == 0
    out = capsys.readouterr().out
    assert "Abrindo o leitor…" in out
    assert order == ["serve"]
