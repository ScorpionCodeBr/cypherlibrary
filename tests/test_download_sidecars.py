"""Testa que os downloads em site/download/ possuem sidecars .sha256 íntegros."""
from __future__ import annotations

import hashlib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOWNLOAD_DIR = ROOT / "site" / "download"
INDEX_HTML = ROOT / "site" / "index.html"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class DownloadSidecarsTests(unittest.TestCase):
    def test_todo_download_tem_sidecar_valido_e_bate_com_index_html(self) -> None:
        artifacts = sorted(
            p for p in DOWNLOAD_DIR.iterdir()
            if p.is_file() and not p.name.endswith(".sha256")
        )
        self.assertTrue(artifacts, "site/download/ não deve estar vazio")
        index_text = INDEX_HTML.read_text(encoding="utf-8")

        for artifact in artifacts:
            with self.subTest(artifact=artifact.name):
                sidecar = DOWNLOAD_DIR / f"{artifact.name}.sha256"
                self.assertTrue(sidecar.is_file(), f"sidecar ausente: {sidecar.name}")
                parts = sidecar.read_text(encoding="utf-8").strip().split()
                self.assertEqual(len(parts), 2)
                expected_hash, listed_name = parts
                self.assertEqual(listed_name.lstrip("*"), artifact.name)
                actual_hash = _sha256_file(artifact)
                self.assertEqual(actual_hash, expected_hash)
                self.assertIn(actual_hash, index_text)


if __name__ == "__main__":
    unittest.main()
