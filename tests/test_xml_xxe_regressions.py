"""Testes de regressão anti-DTD/XXE e BOM UTF-16/UTF-32 nos parsers XML."""
from __future__ import annotations

import io
import unittest
import zipfile

from cypherlibrary.formatcheck import _docx_main_part
from cypherlibrary.metadata import MetadataError, _parse_xml as parse_metadata_xml
from cypherlibrary.portmap import PortMapError, _parse_xml as parse_portmap_xml

_BAD_PAYLOADS = (
    b"<!DOCTYPE root [<!ENTITY x 'boom'>]><root>&x;</root>",
    b"<!doctype root><root/>",
    b"<!entity x 'boom'><root/>",
    b"\xff\xfe<\x00r\x00o\x00o\x00t\x00/\x00>",          # UTF-16 LE BOM
    b"\xfe\xff\x00<\x00r\x00o\x00o\x00t\x00/\x00>",      # UTF-16 BE BOM
    b"\x00\x00\xfe\xff\x00\x00\x00<\x00\x00\x00r\x00\x00\x00/\x00\x00\x00>",  # UTF-32 BE BOM
    b"\xff\xfe\x00\x00<\x00\x00\x00r\x00\x00\x00/\x00\x00\x00>",              # UTF-32 LE BOM
)


class XmlXxeRegressionTests(unittest.TestCase):
    def test_metadata_parse_xml_recusa_dtd_case_insensitive_e_bom(self) -> None:
        for payload in _BAD_PAYLOADS:
            with self.subTest(payload=payload[:20]), self.assertRaises(MetadataError):
                parse_metadata_xml(payload, "META-INF/container.xml")

    def test_portmap_parse_xml_recusa_dtd_case_insensitive_e_bom(self) -> None:
        for payload in _BAD_PAYLOADS:
            with self.subTest(payload=payload[:20]), self.assertRaises(PortMapError):
                parse_portmap_xml(payload, "upnp-description")

    def test_formatcheck_docx_rels_recusa_dtd_case_insensitive_e_bom(self) -> None:
        for payload in _BAD_PAYLOADS:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                zf.writestr("_rels/.rels", payload)
            buf.seek(0)
            with zipfile.ZipFile(buf, "r") as zf, self.subTest(payload=payload[:20]):
                self.assertEqual(_docx_main_part(zf, zf.namelist()), "")

    def test_xml_utf8_legitimo_continua_aceito(self) -> None:
        valid = b'<?xml version="1.0" encoding="UTF-8"?><root attr="ok"/>'
        self.assertEqual(parse_metadata_xml(valid, "ok.xml").tag, "root")
        self.assertEqual(parse_portmap_xml(valid, "ok.xml").tag, "root")


if __name__ == "__main__":
    unittest.main()
