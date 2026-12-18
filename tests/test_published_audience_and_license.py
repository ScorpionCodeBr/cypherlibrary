"""Publishing promises no audience that does not exist, and the
license a person signs is readable before the click.

Hidden clients, 2026-12-18: with the network off and no living
volunteer network, your own article's record still said everyone
who syncs the catalog sees it -- in the present tense, with no
network state anywhere -- so an ordinary person concluded they
had published to the world and waited for readers who never come.
The Write form also preselected an English legal license with no
line saying what any option allows: a signed rights claim the
person could not read.
"""

import re

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.display import DisplaySettings
from cypherlibrary.reader import WRITE_LICENSES, Reader


@pytest.fixture(autouse=True)
def _no_language_pin(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _reader(language="pt-BR"):
    display = DisplaySettings()
    display.language = language
    return Reader(Node(name="audience"), display=display)


def _own_article(reader):
    return reader.node.add_work(
        "# Meu artigo\n\nTexto breve.\n".encode(),
        reader._curator_identity(), title="Meu artigo",
        author="Leitora de Prova", format="md", kind="opinion",
        license="CC BY 4.0")


def test_own_article_with_the_network_off_says_only_you_see_it():
    reader = _reader()
    assert not reader.network.running
    page = reader.work_page(_own_article(reader).work_id).decode()
    assert "Este artigo é seu" in page
    assert "Rede desligada nesta prateleira" in page
    assert "hoje só você vê" in page
    assert "Ainda não existe uma rede viva de voluntários" in page
    # The future stays conditional, and permanence is said plainly.
    assert "Se um dia você conectar" in page
    assert "não dá para apagar nem chamar de volta" in page
    assert "Todo mundo que sincroniza o catálogo enxerga" not in page


def test_own_article_with_the_network_on_promises_no_readers():
    reader = _reader()
    record = _own_article(reader)
    reader.network.settings.enabled = True
    reader.network.running = True
    page = reader.work_page(record.work_id).decode()
    assert "Rede ligada nesta prateleira" in page
    assert "podem ver o que você publicou e copiar o texto" in page
    assert "isso não promete leitores" in page
    assert "ainda não existe uma rede viva de voluntários" in page
    assert "não dá para apagar nem chamar de volta" in page
    assert "Rede desligada" not in page
    assert "Todo mundo que sincroniza o catálogo enxerga" not in page


def test_switched_on_but_not_connected_sends_nothing_now():
    reader = _reader()
    record = _own_article(reader)
    reader.network.settings.enabled = True
    reader.network.running = False
    page = reader.work_page(record.work_id).decode()
    assert "não conectada agora" in page
    assert "Nada sai daqui neste momento" in page
    assert "hoje só você vê" in page


def test_write_and_my_articles_carry_the_same_real_state():
    reader = _reader()
    write = reader.write_page().decode()
    assert "Rede desligada nesta prateleira" in write
    assert "hoje só você vê" in write
    assert "a ficha no catálogo se espalha" not in write.lower()
    inbox = reader.my_articles_page().decode()
    assert "Rede desligada nesta prateleira" in inbox
    assert "para toda prateleira que sincronizar" not in inbox


def test_another_persons_article_keeps_its_own_words():
    reader = _reader()
    record = reader.node.add_work(
        "# De outra\n\nTexto.\n".encode(), Identity.generate(),
        title="De outra", author="Autora", format="md",
        kind="opinion", license="CC BY 4.0")
    page = reader.work_page(record.work_id).decode()
    assert "Este artigo é seu" not in page
    assert "hoje só você vê" not in page


def test_every_license_option_reads_in_portuguese_before_the_click():
    page = _reader().write_page().decode()
    # Recognisable code plus the practical effect, for each option.
    assert "CC BY 4.0" in page and "até comercialmente, citando você" in page
    assert "CC BY-SA 4.0" in page
    assert "adaptações precisam manter esta mesma licença" in page
    assert "CC0 1.0" in page and "domínio público" in page
    assert "sem pedir permissão nem citar você" in page
    assert "Todos os direitos reservados" in page
    assert "precisa pedir a você" in page
    # No English legal label stands where a person must choose.
    assert "public domain dedication)</" not in page
    assert ">All rights reserved<" not in page
    # The preselection explains itself, and irrevocability and the
    # technical limit are said before anything is signed.
    assert "CC BY vem marcada" in page
    assert "não pode ser retirada depois" in page
    assert "não é uma tranca técnica" in page
    assert "o campo abaixo é o que fica assinado" in page


def test_signed_license_values_never_change():
    # Labels moved; the values records sign (and search knows) did
    # not, so old and new records speak the same codes.
    assert WRITE_LICENSES == (
        "CC BY 4.0", "CC BY-SA 4.0",
        "CC0 1.0 (public domain dedication)",
        "All rights reserved")
    reader = _reader()
    page = reader.write_page().decode()
    values = re.findall(
        r'<input type="radio" name="license_choice" value="([^"]+)"',
        page)
    assert values == list(WRITE_LICENSES)
    checked = re.findall(
        r'name="license_choice" value="([^"]+)" checked', page)
    assert checked == ["CC BY 4.0"]
    for number, choice in enumerate(WRITE_LICENSES):
        work_id, _ = reader.publish_text({
            "title": f"Texto {number}", "author": "Autora de Prova",
            "language": "pt", "kind": "opinion",
            "license_choice": choice, "license_custom": "",
            "text": f"Texto número {number}."})
        assert reader.node.records_for(work_id)[0].license == choice


def test_a_kept_choice_and_a_custom_license_come_back_honestly():
    reader = _reader()
    page = reader.write_page(values={
        "license_choice": "CC BY-SA 4.0", "author": "Autora"}).decode()
    assert re.findall(
        r'name="license_choice" value="([^"]+)" checked', page) == [
            "CC BY-SA 4.0"]
    assert "CC BY vem marcada" not in page
    # An edition under its own words preselects no list license it
    # never had; the custom field is what would be signed.
    custom = reader.write_page(values={
        "license_custom": "Licença própria da autora",
        "author": "Autora"}).decode()
    assert 'name="license_choice" value="CC BY 4.0" checked' \
        not in custom
    assert "Licença própria da autora" in custom


def test_the_english_interface_explains_too():
    reader = _reader("en")
    page = reader.work_page(_own_article(reader).work_id).decode()
    assert "The network is off on this shelf" in page
    assert "today only you see it" in page
    write = reader.write_page().decode()
    assert "even commercially, crediting you" in write
    assert "All rights reserved" in write
    assert "not a technical lock" in write
