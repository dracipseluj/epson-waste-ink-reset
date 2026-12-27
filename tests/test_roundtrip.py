"""End-to-end V4 tests using the mock printer and a temporary backup folder."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import epson_usb
from epson_usb.errors import TransportError

import entretien as e
from test_transport import CLOSE, EXIT, SERIAL, UTILITY, SimulatedUSB, forbidden


# Keep this allowlist independent of the implementation under test.
ALLOWED = (52, 53, 48, 49)
OVERFLOW = ((1, b"\x00"), (2, b"\x10"))


@unittest.skipUnless(os.name == "nt", "Windows session lock and WinUSB adapter")
class RoundTripTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(e, "windows_lib", return_value=None))
        self.enterContext(patch.object(e, "api", return_value=forbidden))
        self.enterContext(patch.object(e, "utility_paths", return_value=[UTILITY]))
        self.enterContext(patch.object(epson_usb, "find_devices", return_value=[]))
        self.enterContext(patch.object(e, "print_protocol", side_effect=forbidden))
        self.enterContext(patch("epson_usb.printer.open_transport", side_effect=forbidden))
        self.log = self.enterContext(redirect_stdout(io.StringIO()))
        self.addCleanup(e.set_language, e.LANG)
        e.set_language("en")
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "synthetic"
        self.wheel = Path(os.environ["EPSON_TEST_WHEEL"])
        self.bus = SimulatedUSB(e.make_utility)
        self.factory = self.enterContext(patch.object(e, "make_utility", return_value=self.bus.port))
        self.writes = self.bus.device.eeprom_writes
        self.mem = self.bus.device.config.eeprom
        self.mem.update({i: (i * 37 + 17) % 256 for i in range(2048)})
        self.mem.update(dict(zip(e.SERIAL, SERIAL.encode("ascii"))))
        self.mem.update({47: 0, 50: 14, 51: 1, 252: 65, 253: 1, 254: 0})

    def tearDown(self):
        self.assertFalse(self.bus.port.opened)
        self.assertNotIn(SERIAL, self.log.getvalue())
        self.assertNotIn(str(self.root), self.log.getvalue())
        self.assertTrue(all(addr in ALLOWED for addr, _ in self.writes))

    def image(self):
        return bytes(self.mem[i] for i in range(2048))

    def run_action(self, mode, *answers):
        responses = list(answers)

        def answer(prompt):
            if responses != list(answers):  # The first question selects a backup folder.
                self.assertFalse(self.bus.port.opened, "USB still open during consent")
                self.assertFalse(self.bus.device.in_d4)
            self.assertTrue(responses, f"Unexpected prompt: {prompt}")
            return responses.pop(0)

        with patch("builtins.input", answer):
            e.run(self.wheel, self.root, mode)
        self.assertFalse(responses)
        self.assertFalse(self.bus.port.opened)
        self.assertEqual(self.bus.controls[-2:], [CLOSE, EXIT])

    def backup(self, main, total, status=()):
        self.mem.update({48: main % 256, 49: main // 256, 52: total % 256, 53: total // 256})
        self.bus.device.config.status_extras = status
        self.before = self.image()
        self.run_action("backup")
        self.folder, = self.root.iterdir()
        self.assertEqual((self.folder / "initial.bin").read_bytes(), self.before)
        self.assertEqual(self.writes, [])

    def verify(self):
        existing = set(self.folder.glob("controle-*"))
        writes = self.writes.copy()
        self.run_action("verify", "1")
        self.assertEqual(self.writes, writes)
        new, = set(self.folder.glob("controle-*")) - existing
        return e.load_record(new / "check.json")[0]

    def test_rebound_reset_verify_restore(self):
        # Traverse the complete wire protocol including every EEPROM read.
        self.backup(main=4896, total=9601)
        self.run_action("main4", "1", "YES", "MAIN ET-2800")
        self.assertEqual(self.factory.call_count, 4)
        self.assertEqual(self.writes, [(a, 0) for a in ALLOWED])
        self.assertEqual(self.image(), bytes(0 if i in ALLOWED else b for i, b in enumerate(self.before)))
        op, = self.folder.glob("operation-*")
        report = e.load_record(op / "report.json")[0]
        self.assertEqual(report["compared"], 2048)
        self.assertEqual(report["differences"], sorted(ALLOWED))
        self.assertEqual(report["unexpected"], [])
        self.assertTrue((self.folder / "reset-confirmed.json").is_file())
        check = self.verify()
        self.assertTrue(check["observed_zero"])
        self.assertTrue(check["protected_unchanged"])
        self.assertTrue(check["restore_candidate"])
        self.assertIsNone(check["reboot_detected"])
        self.run_action("restore", "1", "RESTORE ET-2800")
        self.assertEqual(self.writes[4:], [(a, self.before[a]) for a in reversed(ALLOWED)])
        self.assertEqual(self.image(), self.before)
        self.assertTrue((self.folder / "restored.json").is_file())
        self.assertFalse(self.verify()["restore_candidate"])
        self.assertEqual((self.folder / "initial.bin").read_bytes(), self.before)

    def quick_reads(self):
        # Fault and consent cases still exercise real protocol writes on MockTransport.
        self.enterContext(patch.object(epson_usb.EpsonUsbPrinter, "read_cell", side_effect=self.mem.get))

    def test_overflow_does_not_write_an_existing_zero(self):
        self.quick_reads()
        e.set_language("fr")
        self.backup(main=6400, total=11533, status=OVERFLOW)
        self.run_action("main4", "1", "OUI", "MAIN ET-2800")
        self.assertEqual(self.writes, [(52, 0), (53, 0), (49, 0)])
        self.assertFalse((self.folder / "intent-48.json").exists())
        self.bus.device.config.status_extras = ()
        check = self.verify()
        self.assertEqual(check["status"], "ready")
        self.assertTrue(check["observed_zero"])
        self.assertTrue(check["protected_unchanged"])

    def test_cancellation_never_opens_a_writer(self):
        self.quick_reads()
        self.backup(main=6347, total=12217, status=OVERFLOW)
        for consent in (("",), ("NO",), ("YES", ""), ("YES", "RESTORE ET-2800")):
            with self.subTest(consent=consent):
                count = self.factory.call_count
                self.run_action("main4", "1", *consent)
                self.assertEqual(self.factory.call_count, count + 1)
                self.assertFalse((self.folder / "reset.json").exists())
                self.assertFalse(self.writes)

    def test_lost_second_write_acknowledgement(self):
        self.quick_reads()
        self.backup(main=4911, total=9631)
        write_cell = epson_usb.EpsonUsbPrinter.write_eeprom

        def interrupted(printer, addr, value):
            result = write_cell(printer, addr, value)
            if len(self.writes) == 2:
                raise TransportError("reply lost")
            return result

        with patch.object(epson_usb.EpsonUsbPrinter, "write_eeprom", interrupted):
            with self.assertRaises(TransportError):
                self.run_action("main4", "1", "YES", "MAIN ET-2800")
        self.assertEqual(self.writes, [(52, 0), (53, 0)])
        self.assertFalse((self.folder / "reset-confirmed.json").exists())
        check = self.verify()
        self.assertFalse(check["observed_zero"])
        self.assertTrue(check["restore_candidate"])
        self.run_action("restore", "1", "RESTORE ET-2800")
        self.assertEqual(self.writes[2:], [(53, self.before[53]), (52, self.before[52])])
        self.assertEqual(self.image(), self.before)
