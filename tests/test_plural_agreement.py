"""Counts on screen speak real Portuguese, never programmer plural.

The app used to show "0 obra(s) guardada(s)" — a suffix in
parentheses doing the work of grammar. Every count in the reader
now agrees with its noun, adjective, and verb, in Portuguese and
in English, for 0, 1, and 2 or more.
"""

import re

from cypherlibrary.i18n import _PT_BR, format_template

SHELF = ("{0} [[0:work|works]] held here, {1} catalog "
         "[[1:record|records]]. Search runs locally; nothing leaves "
         "this machine unless you connect to the network.")


def test_zero_one_and_many_in_portuguese():
    assert format_template("pt-BR", SHELF, 0, 0).startswith(
        "0 obras guardadas aqui, 0 registros no catálogo.")
    assert format_template("pt-BR", SHELF, 1, 1).startswith(
        "1 obra guardada aqui, 1 registro no catálogo.")
    assert format_template("pt-BR", SHELF, 2, 3).startswith(
        "2 obras guardadas aqui, 3 registros no catálogo.")


def test_zero_one_and_many_in_english():
    assert format_template("en", SHELF, 0, 0).startswith(
        "0 works held here, 0 catalog records.")
    assert format_template("en", SHELF, 1, 1).startswith(
        "1 work held here, 1 catalog record.")


def test_irregular_forms_are_written_out():
    shelf = ("{0} catalog [[0:record|records]], {1} "
             "[[1:work|works]] held here, {2} "
             "[[2:collection|collections]]. Search runs locally.")
    assert "1 coleção." in format_template("pt-BR", shelf, 1, 1, 1)
    assert "3 coleções." in format_template("pt-BR", shelf, 0, 2, 3)
    sync = ("Sync done: reached {0} [[0:shelf|shelves]], {1} new "
            "[[1:work|works]] in the catalog.")
    assert format_template("en", sync, 1, 1) == (
        "Sync done: reached 1 shelf, 1 new work in the catalog.")
    assert format_template("en", sync, 2, 0) == (
        "Sync done: reached 2 shelves, 0 new works in the catalog.")
    verb = "{0} [[0:work|works]] [[0:matches|match]] in the local catalog."
    assert format_template("pt-BR", verb, 1) == (
        "1 obra encontrada no catálogo local.")
    assert format_template("pt-BR", verb, 0) == (
        "0 obras encontradas no catálogo local.")


def test_counts_already_written_for_the_reader_still_agree():
    # Reader._num writes 1.234 / 1,234 before the template sees it.
    assert format_template("pt-BR", SHELF, "1.234", "1").startswith(
        "1.234 obras guardadas aqui, 1 registro")
    assert format_template("en", SHELF, "1,234", "1").startswith(
        "1,234 works held here, 1 catalog record")


def test_like_and_comment_counters_agree():
    assert format_template("pt-BR", "[[0:like|likes]]", 1) == "curtida"
    assert format_template("pt-BR", "[[0:like|likes]]", 0) == "curtidas"
    assert format_template(
        "pt-BR", "[[0:comment|comments]]", 1) == "comentário"
    assert format_template(
        "pt-BR", "[[0:comment|comments]]", 2) == "comentários"


def test_no_programmer_plural_survives_in_the_catalog():
    lazy = re.compile(r"\((s|es|m|ões|aram)\)")
    for source, portuguese in _PT_BR.items():
        assert not lazy.search(source), source
        assert not lazy.search(portuguese), portuguese


def test_every_marked_template_renders_clean_for_0_1_2():
    for source, portuguese in _PT_BR.items():
        if "[[" not in source and "[[" not in portuguese:
            continue
        places = [int(n) for n in re.findall(
            r"\{(\d+)\}", source + portuguese)]
        args = max(places, default=0) + 1
        for count in (0, 1, 2):
            for language in ("pt-BR", "en"):
                out = format_template(language, source,
                                      *([count] * args))
                assert "[[" not in out and "(s)" not in out, out


def test_one_more_forked_list_is_singular_in_portuguese():
    # Found reviewing the fix: one list past the page cap read
    # "e mais 1 assinadas" -- the English needs no marker, the
    # Portuguese does.
    template = ", and {0} more signed at this version"
    assert format_template("pt-BR", template, 1) == (
        ", e mais 1 assinada nesta versão")
    assert format_template("pt-BR", template, 2) == (
        ", e mais 2 assinadas nesta versão")
    assert format_template("en", template, 1) == (
        ", and 1 more signed at this version")
