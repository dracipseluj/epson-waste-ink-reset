"""Offline regression tests for device identity parsing and diagnostic privacy."""

import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock

from epson_usb.epson_ctrl import device_id_frame

import entretien as e


SERIAL = "QA80000001"
ID = b"MFG:EPSON;CMD:ESCPL2,BDC,D4;MDL:ET-2800 Series;CLS:PRINTER;"


class IdentityTests(unittest.TestCase):
    def check_frame(self, raw, accepted):
        printer = Mock(spec_set=["request", "get_serial_number"])
        printer.request.return_value = raw
        printer.get_serial_number.return_value = SERIAL
        with redirect_stdout(io.StringIO()) as log:
            if accepted:
                self.assertEqual(e.identify(printer, diagnostic=True), SERIAL)
                printer.get_serial_number.assert_called_once_with(e.SERIAL)
            else:
                with self.assertRaises(e.Stop):
                    e.identify(printer, diagnostic=True)
                printer.get_serial_number.assert_not_called()

        printer.request.assert_called_once_with(device_id_frame())
        for private in (SERIAL, "DO-NOT-LOG", "DES:", "\x1b"):
            self.assertNotIn(private, log.getvalue().upper())

    def test_valid_headers(self):
        with_length = (len(ID) + 2).to_bytes(2, "big") + ID
        frames = [
            ID,
            b"@EJL ID\r\n" + ID + b"\f",
            b"\x00@EJL ID\r\n" + ID + b"\f",
            b"\x00@BDC PS\r\n" + ID + b"\f",
            b"@BDC DI\r\n" + ID,
            b"di:00:" + ID,
            with_length,
            b"@EJL ID\r\n" + with_length,
            len(ID).to_bytes(2, "big") + ID,
            b"manufacturer : Epson ;model: epson ET-2800 series ;",
            b" MDL : ET-2800 ; MFG : EPSON ;",
            ID + b"MANUFACTURER:EPSON;MODEL:EPSON ET-2800;",
            ID + b"SN:" + SERIAL.encode() + b";DES:DO-NOT-LOG;",
        ]
        for frame in frames:
            with self.subTest(frame=frame):
                self.check_frame(frame, True)

    def test_ambiguous_or_malformed_identity_fails_before_serial_read(self):
        frames = [
            None, b"", b"di:NA;\f", b"@BDC ST2\r\n" + ID,
            b"FG:EPSON;MDL:ET-2800;", b"MDL:ET-2800;", b"MFG:EPSON;",
            b"DES:EPSON ET-2800;", b"MFG:EPSON;DES:MDL:ET-2800;",
            b"MFG:OTHER;MDL:ET-2800;", ID + b"MDL:ET-2803;",
            ID + b"MODEL:ET-2803;", ID + b"MANUFACTURER:OTHER;", ID + b"MFG:;",
            b"MFG:EPSON;MDL:ET-2800,ET-2803;", b"@EJL ID\r\nMFG:EPSON;\0MDL:ET-2800;",
            b"MFG:EPSON;\fMDL:ET-2800;", b"MFG:EPSON;\nMDL:\xffET-2800;",
            b"MFG:EPSON;CMD:ET-2800;", b"MFG:EPSON;MDL:;", b"UNKNOWN" + ID,
            b"\x00\xfa" + ID, b"MFG:DO-NOT-LOG;MDL:" + SERIAL.encode() + b";",
            b"MFG:EPSON;MDL:\x1b[3mET-2800;",
        ]
        for frame in frames:
            with self.subTest(frame=frame):
                self.check_frame(frame, False)

    def test_similar_model_names_do_not_match(self):
        for model in (b"ET-2803", b"L3260", b"ET-2800X", b"ET-28000", b"other ET-2800",
                      b"ET-2800 Series 2", b"ET-2850", b"ET-2800/ET-2803", b"ET-2800\nOTHER"):
            with self.subTest(model=model):
                self.check_frame(ID.replace(b"ET-2800", model), False)

    def test_bad_serial_numbers(self):
        for value in (None, "", "0000000000", "1234567890", "XXXXXXXXXX", "ABC\x00123456"):
            with self.subTest(value=value), self.assertRaises(e.Stop):
                e.checked_sn(value)
