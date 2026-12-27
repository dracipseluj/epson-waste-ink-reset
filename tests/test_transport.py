"""Exercise the WinUSB adapter over a synthetic printer. No driver is loaded."""

import ctypes
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import epson_usb
from epson_usb.backends.mock import MockConfig, MockTransport
from epson_usb.d4 import build_packet
from epson_usb.errors import TransportError

import entretien as e


SERIAL = "QA80000001"
UTILITY = r"\\?\usb#vid_04b8&pid_1187&mi_02#test"
PRINT = SimpleNamespace(path=r"\\?\usb#vid_04b8&pid_1187&mi_01#test")
INIT20 = b"\x00\x20"
INIT10 = b"\x00\x10"
CLOSE = b"\x02\x02\x02\x00"
EXIT = b"\x08"


def frame(payload):
    return build_packet(0, 0, payload, credit=1)


def forbidden(*args, **kwargs):
    raise AssertionError("Native I/O is forbidden in offline tests")


class SimulatedUSB:
    """Route the production adapter's WinUSB function calls to MockTransport."""

    def __init__(self, make_port):
        config = MockConfig(
            serial=SERIAL,
            serial_range=e.SERIAL,
            device_id=b"MFG:EPSON;MDL:ET-2800 Series;",
            enter_reply=frame(b"\xc5\x00"),
            revision=0x10,
        )
        self.transport = MockTransport(config)
        self.transport.open()
        self.device = self.transport.printer
        self.handle = self.device._handle_packet
        self.device._handle_packet = self.reply
        self.drop = set()

        # All native bindings were replaced before constructing the adapter.
        self.port = make_port(UTILITY)
        self.port.open_dev = lambda *args: 1
        self.port.init = self.initialize
        self.port.setting = self.setting
        self.port.pipe = self.pipe
        self.port.policy = lambda *args: True
        self.port.rd = self.read
        self.port.wr = self.write
        self.port.free = Mock(return_value=True)
        self.port.close_dev = Mock(return_value=True)

    @staticmethod
    def initialize(handle, ptr):
        ptr._obj.value = 2
        return True

    @staticmethod
    def setting(handle, index, descriptor):
        descriptor[2], descriptor[4], descriptor[5] = 2, 2, 0xff
        return True

    @staticmethod
    def pipe(handle, alt, index, ptr):
        ptr._obj.kind = 2
        ptr._obj.pipe = (0x89, 0x08)[index]
        ptr._obj.max_packet = 512
        return True

    @property
    def controls(self):
        return [p.payload for p in self.device.d4_packets if p.psid == p.ssid == 0]

    def reply(self, packet):
        if packet.psid == 0:
            if packet.payload in self.drop:
                return
            if packet.payload.startswith(b"\x02"):
                self.device._control_reply(b"\x82\x00\x02\x02")
                return
            if packet.payload == EXIT:
                self.device._control_reply(b"\x88\x00")
                self.device.in_d4 = False
                return
        self.handle(packet)

    def write(self, handle, endpoint, buffer, size, sent, overlapped):
        if endpoint != 0x08:
            raise AssertionError("Unexpected OUT endpoint")
        sent._obj.value = self.transport.write(bytes(buffer[:size]))
        return True

    def read(self, handle, endpoint, buffer, size, received, overlapped):
        if endpoint != 0x89:
            raise AssertionError("Unexpected IN endpoint")
        data = self.transport.read(size)
        if not data:
            ctypes.set_last_error(121)
            return False
        buffer[:len(data)] = data
        received._obj.value = len(data)
        return True


@unittest.skipUnless(os.name == "nt", "WinUSB adapter")
class TransportTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(e, "windows_lib", return_value=None))
        self.enterContext(patch.object(e, "api", return_value=forbidden))
        self.paths = self.enterContext(patch.object(e, "utility_paths", return_value=[UTILITY]))
        self.enterContext(patch.object(epson_usb, "find_devices", return_value=[PRINT]))
        self.protocol = self.enterContext(patch.object(e, "print_protocol", return_value=4))
        self.open = self.enterContext(patch("epson_usb.printer.open_transport", side_effect=forbidden))
        self.enterContext(patch.object(e.time, "sleep"))
        self.log = self.enterContext(redirect_stdout(io.StringIO()))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "fake-backups"
        self.make_port = e.make_utility
        self.bus = SimulatedUSB(self.make_port)
        self.port, self.device = self.bus.port, self.bus.device
        self.factory = self.enterContext(patch.object(e, "make_utility", return_value=self.port))

    def tearDown(self):
        self.assertFalse(self.port.opened)
        self.assertFalse(self.device.eeprom_writes)
        self.assertNotIn(SERIAL, self.log.getvalue())
        self.assertNotIn("private", self.log.getvalue())

    def exercise(self, mode="channel"):
        e.run(Path(os.environ["EPSON_TEST_WHEEL"]), self.root, mode)

    def fresh_bus(self):
        bus = SimulatedUSB(self.make_port)
        self.addCleanup(lambda: self.assertFalse(bus.device.eeprom_writes))
        self.addCleanup(lambda: self.assertFalse(bus.port.opened))
        return bus

    def test_channel_negotiates_10_without_memory_access(self):
        self.exercise()
        self.assertEqual(self.bus.controls[:2], [INIT20, INIT10])
        self.assertEqual(self.bus.controls[-2:], [CLOSE, EXIT])
        self.assertFalse(self.device.frames)
        self.port.free.assert_called_once()
        self.port.close_dev.assert_called_once()
        self.protocol.assert_not_called()

    def test_channel_revision_20_uses_short_close(self):
        self.device.config.revision = 0x20
        self.exercise()
        self.assertNotIn(INIT10, self.bus.controls)
        self.assertEqual(self.bus.controls[-2:], [CLOSE[:-1], EXIT])

    def test_diagnostic_recognizes_ejl_header_without_padding(self):
        self.device.config.reply_prefix = b""
        original = self.device._block
        device_id = self.device.config.device_id

        def wrap(data):
            return b"@EJL ID\r\n" + data + b"\f" if data == device_id else original(data)

        self.device._block = wrap
        self.exercise("diagnostic")
        self.assertEqual(self.device.frames[0][:2], b"di")
        self.assertIn("ET-2800", self.log.getvalue())
        self.assertEqual(self.bus.controls[-2:], [CLOSE, EXIT])

    def test_model_mismatch_stops_before_serial_number(self):
        self.device.config.device_id = b"MFG:EPSON;MDL:ET-2803;DES:ET-2800;SN:private;"
        with self.assertRaises(e.Stop):
            self.exercise("diagnostic")
        self.assertEqual([p[:2] for p in self.device.frames], [b"di"])

    def test_multiple_devices_abort_before_open(self):
        self.paths.return_value = [UTILITY, UTILITY + "-2"]
        with self.assertRaises(e.Stop), e.session_usb(False):
            self.fail("Two devices selected")
        self.factory.assert_not_called()

    def test_utility_only_test_cannot_fall_back(self):
        self.paths.return_value = []
        with self.assertRaises(e.Stop):
            self.exercise()
        self.protocol.assert_not_called()

    def test_unconfirmed_print_protocol_aborts(self):
        self.port.open_dev = lambda *args: None
        with self.assertRaises(e.Stop), e.session_usb(False):
            self.fail("Unconfirmed USBPRINT protocol")
        self.protocol.assert_called_once()
        self.open.assert_not_called()

    def test_confirmed_bidirectional_fallback(self):
        self.port.open_dev = lambda *args: None
        self.protocol.return_value = 2
        self.open.side_effect = None
        self.open.return_value = self.bus.transport
        with e.session_usb(False) as printer:
            self.assertEqual(e.identify(printer), SERIAL)
            self.assertTrue(printer.dry_run)
            self.assertIsNone(printer.write_key)
        self.open.assert_called_once()

    def test_wrong_interface_releases_handles_before_sending(self):
        self.port.setting = lambda *args: True
        with self.assertRaises(e.Stop):
            self.exercise()
        self.assertFalse(self.device.wire_log)
        self.port.close_dev.assert_called_once()
        self.port.free.assert_called_once()

    def test_short_write_aborts(self):
        self.port.wr = lambda *args: True
        with self.assertRaises(e.Stop):
            self.exercise()
        self.assertFalse(self.device.frames)
        self.port.close_dev.assert_called_once()

    def test_retry_only_on_read_open(self):
        self.device.config.refuse_d4 = True
        second = self.fresh_bus()
        self.factory.side_effect = [self.port, second.port]
        self.exercise("diagnostic")
        self.assertEqual(self.factory.call_count, 2)
        self.assertEqual(self.bus.controls, [INIT20])
        self.assertEqual(second.controls[0], INIT10)
        self.assertEqual(second.controls[-2:], [CLOSE, EXIT])
        self.protocol.assert_not_called()

    def test_replaced_interface_aborts_retry(self):
        self.device.config.refuse_d4 = True
        self.paths.side_effect = [[UTILITY], [UTILITY + "-2"]]
        with self.assertRaises(e.Stop):
            self.exercise()
        self.factory.assert_called_once()
        self.assertFalse(self.device.frames)

    def test_no_retry_or_exit_if_write_session_never_initialized(self):
        self.device.config.refuse_d4 = True
        with self.assertRaises(e.Stop), e.session_usb(True):
            self.fail("No D4 Init acknowledgement")
        self.factory.assert_called_once()
        self.assertEqual(self.bus.controls, [INIT20])
        self.protocol.assert_not_called()

    def test_cannot_prepare_on_unresponsive_channel(self):
        self.device.config.refuse_d4 = True
        with self.assertRaises(e.Stop), e.session_usb(False, preparing=True):
            self.fail("Unconfirmed D4 handshake")
        self.factory.assert_called_once()
        self.assertFalse(self.device.frames)

    def test_fragmented_control_and_empty_usb_packets(self):
        fragments = iter([0, 3, 0, 3, 2, 1])

        def split(handle, endpoint, buffer, size, received, overlapped):
            if self.bus.controls == [INIT20]:
                size = next(fragments, size)
                if not size:
                    received._obj.value = 0
                    return True
            return self.bus.read(handle, endpoint, buffer, size, received, overlapped)

        self.port.rd = split
        self.exercise()
        self.assertEqual(self.bus.controls.count(INIT20), 1)
        self.assertEqual(self.bus.controls[-2:], [CLOSE, EXIT])

    def test_late_entry_acknowledgement(self):
        self.device.config.enter_reply = frame(b"") + frame(b"\xc5\x00")
        self.exercise()
        self.assertEqual(self.bus.controls[:2], [INIT20, INIT10])
        self.assertEqual(self.bus.controls[-2:], [CLOSE, EXIT])

    def test_busy_endpoint_gets_no_commands(self):
        def busy(handle, endpoint, buf, size, received, overlapped):
            buf[:7] = b"private"
            received._obj.value = 7
            return True

        self.port.rd = busy
        with self.assertRaises(e.Stop):
            self.exercise()
        self.assertFalse(self.device.wire_log)

    def test_reject_foreign_or_malformed_entry(self):
        for reply in (b"HTTP/1.1 500 private", b"\x15", frame(b"\xc5\x01"),
                      build_packet(2, 2, b"private"), b"\x00\x00\x00\x01\x01\x00"):
            with self.subTest(reply=reply):
                bus = self.fresh_bus()
                self.factory.return_value = bus.port
                bus.device.config.enter_reply = reply
                with self.assertRaises(e.Stop):
                    self.exercise()
                self.assertFalse(bus.controls)
                self.assertFalse(bus.device.frames)

    def test_reject_invalid_init(self):
        for data in (frame(b"\x80\x02\x10")[:7], frame(b"\x7f\x00\x00\x03"),
                     frame(b"\x80\x0b\x10"), frame(b"\x80\x02\x42"),
                     frame(b"\x80\x00\x10"), frame(b"\x55private")):
            with self.subTest(reply=data):
                bus = self.fresh_bus()
                self.factory.return_value = bus.port

                def invalid(packet):
                    if packet.payload == INIT20:
                        bus.device.out.extend(data)
                    else:
                        bus.reply(packet)

                bus.device._handle_packet = invalid
                with self.assertRaises(e.Stop):
                    self.exercise()
                self.assertEqual(bus.controls, [INIT20])
                self.assertFalse(bus.device.frames)

    def test_disconnect_after_open_never_replays(self):
        with patch.object(epson_usb.EpsonUsbPrinter, "read_cell", side_effect=TransportError("lost")) as read:
            with self.assertRaises(TransportError):
                self.exercise("diagnostic")
        read.assert_called_once()
        self.factory.assert_called_once()
        self.protocol.assert_not_called()
        self.port.close_dev.assert_called_once()

    def test_cleanup_does_not_mask_interrupt(self):
        self.port.free.side_effect = OSError("release failed")
        with self.assertRaises(KeyboardInterrupt), e.session_usb(False):
            raise KeyboardInterrupt
        self.port.close_dev.assert_called_once()
        self.assertEqual(self.bus.controls[-2:], [CLOSE, EXIT])

    def test_missing_exit_ack_fails_strict_check(self):
        self.bus.drop.add(EXIT)
        with self.assertRaises(e.Stop):
            self.exercise()
        self.assertEqual(self.bus.controls.count(EXIT), 1)
        self.port.close_dev.assert_called_once()

    def test_failed_release_fails_strict_check(self):
        self.port.free.return_value = False
        with self.assertRaises(e.Stop):
            self.exercise()
        self.port.close_dev.assert_called_once()

    def test_lost_close_ack_before_write_still_attempts_exit(self):
        self.bus.drop.add(CLOSE)
        with self.assertRaises(TransportError), e.session_usb(True):
            raise TransportError("incomplete preflight")
        self.assertEqual(self.bus.controls[-2:], [CLOSE, EXIT])

    def test_lost_close_ack_after_uncertain_write_skips_forced_exit(self):
        self.bus.drop.add(CLOSE)
        with self.assertRaises(TransportError), e.session_usb(True) as printer:
            printer._write_attempted = True
            raise TransportError("acknowledgement lost")
        self.assertEqual(self.bus.controls[-1], CLOSE)
        self.assertNotIn(EXIT, self.bus.controls)
        self.port.free.assert_called_once()
        self.port.close_dev.assert_called_once()
