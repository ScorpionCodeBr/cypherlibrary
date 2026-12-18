"""The help page is the manual, and the safety copy can be found.

Hidden clients reading only the published help found it pointing at
a search that is not on the page, linking to itself for more detail,
and never mentioning Continue reading, comments, or tags, with the
terminal section before reading. The safety copy was reachable only
from Help or Display, its restore command carried an ellipsis
instead of the file's real name, said nothing about how to open the
restored folder, and never warned that the first opening of a book
after restoring pays the reading preparation again. Two copies made
on one day also shared one name.
"""

import http.client
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.backup import create_backup, restore_backup
from cypherlibrary.display import DisplaySettings
from cypherlibrary.reader import Reader

TEXT = b"An original text kept on this shelf for the copy.\n" * 20
NAME = re.compile(r"liv-backup-\d{4}-\d{2}-\d{2}-\d{6}\.zip")


def reader_in(language, node=None):
    settings = DisplaySettings()
    settings.language = language
    return Reader(node or Node(name="empty"), display=settings)


def make_shelf(tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    identity = Identity.generate()
    record = node.add_work(
        TEXT, identity, title="Kept Work", format="txt",
        license="Public domain")
    (shelf / "curator.key").write_text(identity.private_key_hex + "\n")
    return shelf, node, record


def test_help_never_points_at_a_search_or_a_page_that_is_not_there():
    for language, ghost, self_link in (
            ("pt-BR", "A busca acima",
             'Mais detalhes na <a href="/help">'),
            ("en", "Search above",
             'More detail on the <a href="/help">')):
        page = reader_in(language).help_page().decode()
        assert ghost not in page, language
        assert self_link not in page, language
        # The search is named where it really lives.
        assert '<a href="/shelf">' in page, language
    # The first-run guide elsewhere still offers the help page.
    home = reader_in("pt-BR").home().decode()
    assert 'Mais detalhes na <a href="/help">' in home


def test_help_covers_reading_comments_tags_collections_and_new_books():
    page = reader_in("pt-BR").help_page().decode()
    for needle in (
            "Continuar lendo", "Marcar onde você parou",
            "comentários", "curtida", "etiquetas",
            "Coleções", "Livros novos",
            'href="/collections"', 'href="/channel"'):
        assert needle in page, needle
    # Only what the product does: nothing is tracked by itself,
    # likes are an article thing, following downloads nothing by
    # itself and switches no network on, and a new book downloads
    # on the reader's confirmation.
    assert "nada é acompanhado sozinho" in page
    assert "artigo" in page
    assert "não baixa nada sozinho" in page
    assert "você confirma" in page
    # No English leftovers in the new sections.
    for leftover in ("Continue reading", "Comments and likes",
                     "signed reading lists", "Tags are"):
        assert leftover not in page, leftover


def test_help_puts_reading_before_the_terminal():
    page = reader_in("pt-BR").help_page().decode()
    # Section headings themselves, in order (the clickable
    # contents repeats their words at the top, so a plain search
    # of the page would find the contents, not the sections).
    headings = re.findall(r"<h2[^>]*>(.*?)</h2>", page)
    terminal = "Para quem opera uma prateleira pelo terminal"
    for heading in ("Encontrar e ler", "Continuar lendo",
                    "Dentro de um livro longo"):
        assert headings.index(heading) < headings.index(terminal)
    # The operator section is the last one on the page.
    assert "terminal" in headings[-1], headings


def test_the_safety_copy_sits_in_the_main_navigation():
    for language, label in (("pt-BR", "Cópia de segurança"),
                            ("en", "Safety copy")):
        page = reader_in(language).home().decode()
        nav = re.search(r"<nav aria-label=.*?</nav>", page, re.S)
        assert nav, language
        assert f'<a href="/backup">{label}</a>' in nav.group(0)
        assert nav.group(0).count("<a href=") == 12, nav.group(0)


def request(base, method, path, body=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=30)
    headers = ({"Content-Type": "application/x-www-form-urlencoded"}
               if body is not None else {})
    conn.request(method, path, body=body, headers=headers)
    response = conn.getresponse()
    data = response.read()
    out = (response.status,
           {k.lower(): v for k, v in response.getheaders()}, data)
    conn.close()
    return out


def test_backup_name_carries_the_time_and_the_page_names_that_file(
        tmp_path):
    _shelf, node, _record = make_shelf(tmp_path)
    server, base = serve_reader_in_thread(node)
    try:
        status, _h, page = request(base, "GET", "/backup")
        assert status == 200
        page = page.decode()
        named = NAME.findall(page)
        assert named and len(set(named)) == 1, named
        assert "....zip" not in page
        assert (f"cypherlibrary --data restored-shelf restore "
                f"{named[0]}") in page
        token = re.search(r'name="token" value="([^"]+)"', page)
        filename = re.search(r'name="filename" value="([^"]+)"', page)
        assert token and filename and filename.group(1) == named[0]
        status, headers, data = request(
            base, "POST", "/backup",
            urlencode({"token": token.group(1),
                       "filename": filename.group(1)}))
        assert status == 200 and data.startswith(b"PK")
        # The file that arrives is the file the command names, even
        # if the page sat open across a minute before the click.
        assert named[0] in headers["content-disposition"]
        # A tampered name never reaches the disk or the header: the
        # server falls back to a name of its own.
        status, headers, data = request(
            base, "POST", "/backup",
            urlencode({"token": token.group(1),
                       "filename": "../../evil.zip"}))
        assert status == 200 and "evil" not in \
            headers["content-disposition"]
        assert NAME.search(headers["content-disposition"])
    finally:
        server.shutdown()
        server.server_close()


def test_restore_page_says_the_next_step_and_the_repaid_preparation(
        tmp_path):
    _shelf, node, _record = make_shelf(tmp_path)
    page = reader_in("pt-BR", node).backup_page().decode()
    # The installed app offers no folder choice, said plainly, and
    # the real way in is --data on the restored folder.
    assert "não deixa escolher a pasta" in page
    assert "cypherlibrary --data restored-shelf read --open" in page
    # The caches stay out, so the first opening pays again.
    assert "primeira abertura" in page and "demorar de novo" in page
    # Restoring answers in Portuguese first now; the page says so,
    # and names the cut-copy salvage and its honest limit.
    assert "responde em português primeiro" in page
    assert "cortada no meio" in page
    assert "Código de saída 3" in page
    assert "....zip" not in page
    assert "esse único comando" not in page


def test_the_printed_restore_command_really_restores(tmp_path):
    """The oracle is the command itself, run as printed (only the
    program name swapped for this interpreter), not the page's
    say-so; the read command's options are the parser's own."""
    shelf, node, record = make_shelf(tmp_path)
    page = Reader(node).backup_page().decode()
    command = re.search(
        r"cypherlibrary --data restored-shelf restore (\S+\.zip)",
        page)
    assert command, page[-2000:]
    work = tmp_path / "elsewhere"
    work.mkdir()
    create_backup(shelf, work / command.group(1), include_keys=True)
    env = dict(os.environ,
               PYTHONPATH=str(Path(__file__).resolve().parents[1]))
    done = subprocess.run(
        [sys.executable, "-m", "cypherlibrary", "--data",
         "restored-shelf", "restore", command.group(1)],
        cwd=work, env=env, capture_output=True, text=True,
        timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
    restored = Node("restored", path=work / "restored-shelf")
    assert restored.get_work(record.work_id) == TEXT
    help_done = subprocess.run(
        [sys.executable, "-m", "cypherlibrary", "read", "--help"],
        cwd=work, env=env, capture_output=True, text=True,
        timeout=120)
    assert help_done.returncode == 0 and "--open" in help_done.stdout


def test_a_copy_with_the_old_date_only_name_still_restores(tmp_path):
    shelf, _node, record = make_shelf(tmp_path)
    old = tmp_path / "liv-backup-2026-12-18.zip"
    create_backup(shelf, old, include_keys=True)
    restored_dir = tmp_path / "restored"
    restore_backup(old, restored_dir)
    assert Node("r", path=restored_dir).get_work(
        record.work_id) == TEXT
