"""No printer required. Guard the bilingual notice and both distribution formats."""
import io
import os
from contextlib import redirect_stdout
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import entretien as app
from tools import build

ROOT = Path(__file__).resolve().parents[1]


class Notices(TestCase):
    def test_runtime_notice_precedes_hardware_in_both_languages(self):
        self.addCleanup(app.set_language, app.LANG)
        for language, phrase in (("fr", "le logiciel est gratuit"), ("en", "free of charge")):
            for mode in ("diagnostic", "backup", "verify", "restore", "main4", "channel"):
                with self.subTest(language=language, mode=mode):
                    output = io.StringIO()
                    snapshots = []
                    with redirect_stdout(output), patch.object(
                            app, "run", side_effect=lambda *args: snapshots.append(output.getvalue())):
                        self.assertEqual(app.main(["-", ".", mode, language]), 0)
                    self.assertEqual(len(snapshots), 1)
                    self.assertIn(phrase, snapshots[0])

    def test_customer_text_matches_licence_and_guides(self):
        terms = (ROOT / "LICENSE").read_text("utf-8")
        script = (ROOT / build.SCRIPT).read_text("utf-8-sig")
        for name in ("README.fr.md", "README.md"):
            guide = (ROOT / name).read_text("utf-8")
            notice, = [line[2:] for line in guide.splitlines() if line.startswith("> Waste Ink Reset ")]
            self.assertIn(notice, terms)
            self.assertIn(notice, script)
        self.assertIn("Dracip Seluj", terms)

    def test_pinned_wheel_notice_kept(self):
        with ZipFile(os.environ["EPSON_TEST_WHEEL"]) as z:
            original = z.read("epson_usb/LICENSE").decode().strip()
        self.assertIn(original, (ROOT / "THIRD_PARTY.md").read_text("utf-8"))

    def test_bundle_keeps_both_documents_and_notice_before_engine(self):
        script = build.render().decode("utf-8-sig").replace("\r\n", "\n")
        for name in ("LICENSE", "THIRD_PARTY.md"):
            self.assertIn((ROOT / name).read_text("utf-8").strip(), script)
        self.assertLess(script.index("if ($AvisClient -or $Licence)"), script.index("$engine = @'"))
        self.assertNotIn("Join-Path $PSScriptRoot $file", script)

    def test_unsafe_terms_cannot_break_out_of_embedded_string(self):
        shell = (ROOT / build.SCRIPT).read_text("utf-8-sig")
        with patch.object(Path, "read_text", return_value="example\n'@\nunsafe"):
            with self.assertRaises(ValueError):
                build.inline_terms(shell)
