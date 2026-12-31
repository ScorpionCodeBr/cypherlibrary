"""Hostile spellings refused in words, and a waiting page that
does not hammer the shelf (hidden clients on 0.42.27).

Technical F1/F3: ``sync`` let URLs with a space/tab/control
character in the host, a non-numeric port, embedded credentials
or a fragment past its scheme/netloc check; the HTTP stack then
answered with a raw ``InvalidURL`` traceback, or dialed the
credential as part of the host and echoed it in the failure.
Sync now judges every URL with ``is_valid_peer_address`` -- the
same judge peer announcements use -- before anything dials, and
the refusal never echoes embedded credentials.

Technical F2: ``check-release`` parsed its manifest with the
plain JSON parser, so a manifest nested thousands of levels
deep died with a raw ``RecursionError`` traceback, while the
same file in ``import-catalog`` was refused in plain words.
The manifest now goes through ``loads_bounded_json``, the
bounded parser every other hostile-input importer uses.

Hurried F1: the first stocking waiting page moved on with a
meta refresh of ZERO seconds; following it the way a browser
does produced 228 requests in 2.9 seconds (~5.2 MB of local
traffic) for one wait. The first page now waits one second --
still effectively immediate for a person, and bounded.
"""

import pytest

from cypherlibrary.cli import main
from cypherlibrary.node import Node
from cypherlibrary.reader import Reader
from cypherlibrary.release_check import load_manifest_file

HOSTILE_SYNC_URLS = [
    "http://exa mple.com/",
    "http://exa\tmple.com/",
    "http://127.0.0.1:abc/",
    "http://127.0.0.1:9/\x01\x02",
    "http://127.0.0.1:99999/",
    "http://user:pass@127.0.0.1:9/",
    "http://127.0.0.1:9/#frag",
]


@pytest.mark.parametrize("url", HOSTILE_SYNC_URLS)
def test_sync_hostile_url_refused_in_words(tmp_path, capsys, url):
    code = main(["--data", str(tmp_path / "shelf"), "sync", url])
    assert code == 1
    err = capsys.readouterr().err
    assert err.splitlines()[0].startswith("Não é um endereço de prateleira")
    assert "Nada foi sincronizado" in err
    assert "Traceback" not in err
    assert "InvalidURL" not in err


def test_sync_refusal_never_echoes_embedded_credentials(tmp_path, capsys):
    code = main(["--data", str(tmp_path / "shelf"), "sync",
                 "http://user:pass@127.0.0.1:9/"])
    assert code == 1
    captured = capsys.readouterr()
    assert "user:pass" not in captured.out + captured.err
    assert "pass@" not in captured.out + captured.err


def test_check_release_deeply_nested_manifest_refused_in_words(
        tmp_path, capsys):
    deep = tmp_path / "deep.json"
    levels = 20_000
    deep.write_text('{"a":' * levels + "1" + "}" * levels,
                    encoding="utf-8")
    code = main(["check-release", str(deep)])
    assert code == 1
    err = capsys.readouterr().err
    assert err.startswith("Verificação de release recusada:")
    assert "nested too deeply" in err
    assert "Traceback" not in err
    assert "RecursionError" not in err


def test_load_manifest_file_deep_nesting_is_value_error(tmp_path):
    deep = tmp_path / "deep.json"
    levels = 20_000
    deep.write_text('{"a":' * levels + "1" + "}" * levels,
                    encoding="utf-8")
    with pytest.raises(ValueError):
        load_manifest_file(deep)


def test_stocking_first_waiting_page_waits_one_second(tmp_path):
    reader = Reader(Node(str(tmp_path / "shelf")))
    page = reader.stocking_page("starter").decode()
    assert 'content="1; url=/stocking/' in page
    assert 'content="0; url=' not in page
