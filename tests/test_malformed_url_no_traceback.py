"""Malformed URLs a person can type must be refused in words,
never with a raw traceback (hidden clients on 0.42.11, tech,
ALTA): ``sync http://[::1`` — an IPv6 bracket left unclosed —
crashed the CLI with ``ValueError: Invalid IPv6 URL`` from inside
``urlparse``, in the very round that had just taught sync's other
failures to lead in Portuguese. The same unguarded parse sat in
the fetch-list checker (a list is third-party input), in the
rendezvous server check, in ``is_public_address`` and in both
redirect handlers (a redirect target is peer input). Every one of
those now names the problem instead of raising it.
"""

import json

import pytest

from cypherlibrary.cli import main
from cypherlibrary.fetchlist import (
    FetchListError,
    download_work,
    parse_fetch_list,
    url_problem,
)
from cypherlibrary.node import _SameOriginRedirect
from cypherlibrary.peers import is_public_address
from cypherlibrary.rendezvous import RendezvousError, _checked_server_url

BAD = "http://[::1"
BAD_WORK = "http://[::1/book.txt"


def test_sync_unclosed_ipv6_leads_in_portuguese(tmp_path, capsys):
    code = main(["--data", str(tmp_path / "shelf"), "sync", BAD])
    assert code == 1
    err = capsys.readouterr().err
    assert err.splitlines()[0].startswith("Não é um endereço de prateleira")
    assert "Nada foi sincronizado" in err
    assert "Traceback" not in err
    assert "ValueError" not in err


def test_sync_unclosed_ipv6_among_good_urls_refuses_all(tmp_path, capsys):
    code = main(["--data", str(tmp_path / "shelf"), "sync",
                 "http://127.0.0.1:9", BAD])
    assert code == 1
    err = capsys.readouterr().err
    assert "Não é um endereço de prateleira" in err
    assert "Traceback" not in err


def test_url_problem_names_an_unparseable_url():
    problem = url_problem(BAD_WORK)
    assert "cannot be parsed" in problem


def test_is_public_address_fails_closed_on_unparseable():
    assert is_public_address(BAD) is False
    assert is_public_address("http://[::1]:8788") is False


def test_fetch_list_marks_unparseable_entry_without_raising():
    listing = {"format": "cypherlibrary-fetch-list/1", "works": [
        {"url": BAD_WORK, "title": "X", "license": "Public domain"}]}
    plan = parse_fetch_list(json.dumps(listing).encode())
    assert len(plan.entries) == 1
    assert "cannot be parsed" in plan.entries[0].problem


def test_fetch_list_cli_unparseable_entry_no_traceback(tmp_path, capsys):
    listing = tmp_path / "list.json"
    listing.write_text(json.dumps(
        {"format": "cypherlibrary-fetch-list/1", "works": [
            {"url": BAD_WORK, "title": "X",
             "license": "Public domain"}]}), encoding="utf-8")
    code = main(["--data", str(tmp_path / "shelf"), "fetch-list",
                 str(listing)])
    captured = capsys.readouterr()
    assert "Traceback" not in captured.out + captured.err
    assert "cannot be parsed" in captured.out + captured.err
    assert code == 0  # a dry run reports the entry's problem


def test_rendezvous_server_url_unparseable_is_a_named_refusal():
    with pytest.raises(RendezvousError):
        _checked_server_url(BAD)


def test_rendezvous_lookup_cli_no_traceback(tmp_path, capsys):
    code = main(["--data", str(tmp_path / "shelf"), "rendezvous-lookup",
                 BAD, "a" * 64])
    assert code == 1
    err = capsys.readouterr().err
    assert "No usable rendezvous presence" in err
    assert "Traceback" not in err
    assert "ValueError" not in err


def test_node_redirect_to_unparseable_address_is_refused():
    handler = _SameOriginRedirect()
    request = type("Req", (), {"full_url": "http://shelf.example:8788"})()
    with pytest.raises(Exception) as caught:
        handler.redirect_request(request, None, 302, "Found", {}, BAD)
    assert "redirect refused" in str(caught.value)


def test_fetch_download_unparseable_entry_raises_fetch_error():
    entry = parse_fetch_list(json.dumps(
        {"format": "cypherlibrary-fetch-list/1", "works": [
            {"url": BAD_WORK, "title": "X",
             "license": "Public domain"}]}).encode()).entries[0]
    with pytest.raises(FetchListError):
        download_work(entry)
