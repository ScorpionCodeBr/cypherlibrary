"""Hidden clients on 0.42.3 (comum 8, tecnico 6.5, apressado 7).

Real failures fixed in 0.42.4:

- apressado F2 (ALTA): a stale progress form (an older tab)
  silently rewound a newer save -- 80% became 10%, bookmark and
  all, with no word anywhere. The form now carries the saved
  state it was rendered from; a stale form that would rewind is
  refused with the newer percent named, and a form rendered
  from the current state may still step back on purpose.
- apressado F1 (MEDIA): the same note posted from a second tab
  signed a second identical note, because each tab renders its
  own submission id. The reader now refuses an exact duplicate
  of the shelf's own note about a work, handing the words back.
- tecnico F1 (MEDIA/ALTA): the listing family (health, trust
  list, peers, holders list, note list, pledge list, key
  list/status, collection list, follow list, policy show,
  reputation) spoke English only. Each now leads in Portuguese,
  with the English lines unchanged under their label.
- tecnico F2 (ALTA): ``add`` followed a symbolic link and
  signed whatever it pointed at. It now refuses the link and
  names the remedy.
- tecnico F3 (MEDIA): ``add`` read a 600 MiB file whole, no cap
  and no word. It now refuses, from the stated size, anything
  over the 512 MiB per-work cap every way in already shares.
- tecnico F5 (MEDIA): an oversize bundle said ``bundle over N
  bytes``, neither cap nor size. It now says which is which.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.bundle import BundleError, import_bundle
from cypherlibrary.cli import main as cli_main
from cypherlibrary.reader import Reader

TEXT = "Capítulo um.\n".encode("utf-8")


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="shelf", path=tmp_path)
    record = node.add_work(TEXT, Identity.generate(),
                           title="Biblioteca Livre", author="Autora",
                           format="txt")
    return node, record


def test_stale_progress_form_cannot_rewind_a_newer_save(shelf):
    node, record = shelf
    reader = Reader(node)
    reader.save_progress(record.work_id, "reading", "80",
                         "marcador novo")
    base = ("reading", 10, "marcador velho")
    with pytest.raises(ValueError) as refused:
        reader.save_progress(record.work_id, "reading", "10",
                             "marcador velho", base=base)
    assert "80%" in str(refused.value)
    entry = reader.reading.get(record.work_id)
    assert (entry.percent, entry.note) == (80, "marcador novo")


def test_fresh_progress_form_may_step_back_on_purpose(shelf):
    node, record = shelf
    reader = Reader(node)
    reader.save_progress(record.work_id, "reading", "80", "cap 8")
    reader.save_progress(record.work_id, "reading", "10", "cap 1",
                         base=("reading", 80, "cap 8"))
    assert reader.reading.get(record.work_id).percent == 10


def test_progress_form_carries_the_state_it_was_rendered_from(shelf):
    node, record = shelf
    reader = Reader(node)
    reader.save_progress(record.work_id, "reading", "42", "cap 4")
    page = reader._progress_form(record.work_id)
    assert 'name="base_status" value="reading"' in page
    assert 'name="base_percent" value="42"' in page
    assert 'name="base_note" value="cap 4"' in page


def test_same_note_from_a_second_tab_is_not_signed_twice(shelf):
    node, record = shelf
    reader = Reader(node)
    fields = {"text": "Gostei muito.", "kind": "comment",
              "submission_id": "a" * 32}
    reader.add_note(record.work_id, fields)
    fields = dict(fields, submission_id="b" * 32)
    with pytest.raises(ValueError):
        reader.add_note(record.work_id, fields)
    assert len(node.notes_for(record.work_id)) == 1
    # A different note from the same shelf still posts.
    reader.add_note(record.work_id,
                    dict(fields, text="Outra nota.",
                         submission_id="c" * 32))
    assert len(node.notes_for(record.work_id)) == 2


def test_add_refuses_a_symbolic_link(tmp_path, capsys):
    target = tmp_path / "real.txt"
    target.write_bytes(TEXT)
    link = tmp_path / "book.txt"
    link.symlink_to(target)
    assert cli_main(["--data", str(tmp_path / "shelf"),
                     "add", str(link), "--title", "Livro"]) == 1
    err = capsys.readouterr().err
    assert "atalho" in err
    assert "Refused" in err


def test_add_refuses_a_work_over_the_shared_cap(tmp_path, capsys):
    big = tmp_path / "big.txt"
    with open(big, "wb") as handle:
        handle.truncate(512 * 1024**2 + 1)
    assert cli_main(["--data", str(tmp_path / "shelf"),
                     "add", str(big), "--title", "Livro"]) == 1
    err = capsys.readouterr().err
    assert "536870913" in err
    assert "536870912" in err


LISTINGS = [
    (("trust", "list"), "Nenhum curador está bloqueado"),
    (("peers",), "ainda não conhece outras"),
    (("collection", "list"), "Ainda não há coleções"),
    (("key", "list"), "ainda não soube de nenhuma"),
    (("holders", "list"), "ainda não aprendeu nenhuma"),
    (("pledge", "list"), "não assumiu nenhum compromisso"),
    (("reputation",), "Ainda não há reputação"),
    (("follow", "list"), "não segue nenhum curador"),
    (("policy", "show"), "não tem regra de fixação"),
    (("health",), "Saúde da replicação:"),
]


@pytest.mark.parametrize("argv,lead", LISTINGS)
def test_listings_lead_in_portuguese(tmp_path, capsys, argv, lead):
    assert cli_main(["--data", str(tmp_path / "shelf"),
                     *argv]) == 0
    out = capsys.readouterr().out
    first = out.splitlines()[0]
    assert lead in first
    assert "Detalhe técnico, em inglês" in out


def test_note_list_leads_in_portuguese(shelf, tmp_path, capsys):
    node, record = shelf
    assert cli_main(["--data", str(tmp_path),
                     "note", "list", record.work_id]) == 0
    out = capsys.readouterr().out
    assert "Não há notas assinadas" in out.splitlines()[0]


def test_oversize_bundle_states_cap_and_size(tmp_path):
    raw = b"x" * (64 * 1024**2 + 5)
    with pytest.raises(BundleError) as refused:
        import_bundle(Node(name="shelf", path=tmp_path), raw)
    message = str(refused.value)
    assert "exceeds the cap of 67108864 bytes" in message
    assert "at least 67108869 bytes" in message
