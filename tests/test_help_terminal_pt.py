"""The help terminal section carries no English leftovers in pt-BR."""
from cypherlibrary.i18n import translate

KEY = ("<br>The reader's network page does this by itself once switched "
       "on; the command remains for operators. With the network off, "
       "opening this reader contacts no one.</li>"
       "<li>Import a file someone handed you — a catalog bundle or a "
       "starter-commons package:<br>")

def test_terminal_help_fragment_is_portuguese():
    out = translate("pt-BR", KEY)
    assert "network page does this" not in out
    assert "Import a file" not in out
    assert "página da rede" in out and "Importar um arquivo" in out
