"""No transport and no real device files. Test snapshots, authorization and failure paths."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import entretien as e

SN = "QA90000002"


def image(main=5100, total=10000):
    data = bytearray(2048)
    data[48:50] = main.to_bytes(2, "little")
    data[50] = 20
    data[52:54] = total.to_bytes(2, "little")
    data[54:56] = bytes((104, 94))
    data[252] = 130
    data[1604:1614] = SN.encode("ascii")
    return data


class SavedSession(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / e.token()
        self.root.mkdir()
        self.data = image()
        self.path = self.root / "initial.json"
        (self.root / "initial.bin").write_bytes(self.data)
        self.record = dict(version=4, model="ET-2800", profile=e.PROFILE, session=self.root.name,
                           serial=SN, type="initial", complete=True, firmware="FAKE",
                           status="ready", pass_sha256=[e.digest(self.data)]*2)
        e.save_record(self.path, self.record)
        self.ref = e.original(self.root, SN)

    def test_wrong_serial(self):
        with self.assertRaises(e.Stop):
            e.original(self.root, "QA90000003")

    def test_binary_changed(self):
        self.path.with_suffix(".bin").write_bytes(bytes(2048))
        with self.assertRaises(e.Stop):
            e.original(self.root, SN)

    def test_bad_json_signature(self):
        self.path.write_bytes(self.path.read_bytes() + b" ")
        with self.assertRaises(e.Stop):
            e.original(self.root, SN)

    def test_reject_old_backup(self):
        self.path.unlink()
        self.path.with_suffix(".sha256").unlink()
        e.save_record(self.path, dict(self.record, version=3))
        with self.assertRaises(e.Stop):
            e.original(self.root, SN)

    def test_exclusive_backup(self):
        original = self.path.read_bytes()
        with self.assertRaises(FileExistsError):
            e.save_record(self.path, dict(self.record, version=98))
        self.assertEqual(original, self.path.read_bytes())

    def test_foreign_byte_before(self):
        self.data[1700] ^= 1
        with self.assertRaises(e.Stop):
            e.plan(self.root, self.ref, self.ref._replace(bank=bytes(self.data)), "main4")

    def test_changed_firmware(self):
        with self.assertRaises(e.Stop):
            e.plan(self.root, self.ref, self.ref._replace(fw="CHANGED"), "main4")

    def test_restore_requires_receipt_and_intent(self):
        self.data[52] = 0
        with self.assertRaises(e.Stop):
            e.restore_plan(self.root, self.ref, self.data)
        e.save_record(self.root/"reset.json", e.receipt(self.ref, self.root))
        with self.assertRaises(e.Stop):
            e.restore_plan(self.root, self.ref, self.data)
        e.save_record(self.root/"intent-52.json", e.intent(self.ref, 52))
        self.assertEqual(e.restore_plan(self.root, self.ref, self.data), {52: 16})
        self.data[52] = 17
        with self.assertRaises(e.Stop):
            e.restore_plan(self.root, self.ref, self.data)

    def test_cannot_reuse_changed_session(self):
        e.save_record(self.root/"reset.json", e.receipt(self.ref, self.root))
        with self.assertRaises(e.Stop):
            e.plan(self.root, self.ref, self.ref, "main4")
        for addr in e.TRACK + e.PROTECTED:
            current = self.data.copy()
            current[addr] ^= 1
            with self.subTest(addr=addr), self.assertRaises(e.Stop):
                e.restore_plan(self.root, self.ref, current)

    def test_all_interrupted_prefixes_restore_only_written_bytes(self):
        e.save_record(self.root/"reset.json", e.receipt(self.ref, self.root))
        for i, addr in enumerate((52, 53, 48, 49), 1):
            self.data[addr] = 0
            e.save_record(self.root/f"intent-{addr}.json", e.intent(self.ref, addr))
            restored = self.data.copy()
            restored[1824] ^= 1  # unrelated, never written
            changes = e.restore_plan(self.root, self.ref, restored)
            self.assertEqual(len(changes), i)
            for a, v in changes.items():
                restored[a] = v
            self.assertEqual(restored[1824], 1)
            restored[1824] ^= 1
            self.assertEqual(bytes(restored), self.ref.bank)


class Scope(unittest.TestCase):
    def test_realistic_ranges(self):
        for total in (8123, 9754, 11400):
            main = 51*total//100
            self.assertEqual(e.eligibility(image(main, total), "ready"), "rebound")
            for delta in (-1, 1):
                with self.assertRaises(e.Stop):
                    e.eligibility(image(main+delta, total), "ready")
        self.assertEqual(e.eligibility(image(6346, 9101), "overflow"), "overflow")

    def test_only_expected_status_and_limits(self):
        for main, total, status in ((0, 0, "ready"), (1, 2, "ready"), (6400, 5000, "overflow"),
                                    (6345, 9020, "overflow"), (6400, 9000, "ready"),
                                    (5100, 10000, "other"), (5100, 10000, "overflow")):
            with self.subTest(main=main), self.assertRaises(e.Stop):
                e.eligibility(image(main, total), status)

    def test_protected_fields(self):
        for addr, value in ((47, 1), (51, 14), (253, 6), (254, 1)):
            data = image()
            data[addr] = value
            with self.assertRaises(e.Stop):
                e.eligibility(data, "ready")

    def test_unknown_modes_have_no_path_to_device(self):
        with patch.object(e, "session_usb", side_effect=AssertionError):
            for mode in ("reset", "main", "force", "write"):
                with self.assertRaises(e.Stop):
                    e.run(None, None, mode)

    def test_demo_has_no_io(self):
        self.addCleanup(e.set_language, e.LANG)
        for lang in ("fr", "en"):
            with patch.object(e, "run", side_effect=AssertionError), redirect_stdout(io.StringIO()) as log:
                self.assertEqual(e.main(["-", "-", "demo", lang]), 0)
                self.assertIn("0,00 %" if lang == "fr" else "0.00 %", log.getvalue())
