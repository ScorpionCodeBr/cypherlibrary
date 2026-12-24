"""Testes unitários para cypherlibrary.release_check."""
from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from cypherlibrary import __version__
from cypherlibrary.release_check import check_release_manifest, parse_version


class LivReleaseCheckTests(unittest.TestCase):
    def test_compara_versao_e_valida_sha256_de_artefato(self) -> None:
        self.assertEqual(parse_version("v0.33.0"), (0, 33, 0))
        with tempfile.TemporaryDirectory() as tmp:
            art = Path(tmp) / "cypherlibrary.pyz"
            data = b"conteudo-teste-liv"
            art.write_bytes(data)
            good_sha = hashlib.sha256(data).hexdigest()

            ok = check_release_manifest(
                {"version": "0.41.0", "artifacts": {"cypherlibrary.pyz": good_sha}},
                installed_version=__version__,
                artifact_path=art,
            )
            self.assertTrue(ok["update_available"])
            self.assertTrue(ok["artifact_ok"])

            bad = check_release_manifest(
                {"version": __version__, "artifacts": {"cypherlibrary.pyz": "f" * 64}},
                installed_version=__version__,
                artifact_path=art,
            )
            self.assertFalse(bad["update_available"])
            self.assertFalse(bad["artifact_ok"])

        with self.assertRaises(ValueError):
            parse_version("invalida")


if __name__ == "__main__":
    unittest.main()
