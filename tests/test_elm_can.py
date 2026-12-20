"""Raw Volvo A6 over an ELM327, driven by a fake serial port so the framing and
parsing are exercised without hardware."""

import unittest

from volvo_diag.protocol import volvo
from volvo_diag.transport.base import TransportError
from volvo_diag.transport.elm_can import ElmCanLink, _looks_like_bt
from volvo_diag.transport.volvo_ecm import VolvoEcm


class FakeElm:
    """Minimal ELM327: answers AT commands with OK, ATZ with a version, and the
    ECM coolant request (id 0x0005) with a real captured-style response line."""

    def __init__(self, version="ELM327 v1.5"):
        self.version = version
        self._out = bytearray()
        self.sent = []

    def reset_input_buffer(self):
        self._out.clear()

    def write(self, data):
        cmd = data.decode("latin-1").strip().upper()
        self.sent.append(cmd)
        if cmd == "ATZ":
            self._out += (self.version + "\r\r>").encode()
        elif cmd == "CD11A60005010000":                 # A6 read, group 0x11, id 0x0005
            self._out += b"00 40 00 21 CE 11 E6 00 05 0B 76\r\r>"
        else:
            self._out += b"OK\r\r>"

    def read(self, n):
        chunk = bytes(self._out[:n])
        del self._out[:n]
        return chunk

    def close(self):
        pass


class ElmCanLinkTest(unittest.TestCase):
    def _open(self, **kw):
        link = ElmCanLink("fake", serial=FakeElm(**kw))
        link.open()
        return link

    def test_setup_sends_raw_can_commands(self):
        link = self._open()
        for cmd in ("ATSP7", "ATCAF0", "ATH1"):
            self.assertIn(cmd, link._ser.sent)

    def test_rejects_non_elm(self):
        link = ElmCanLink("fake", serial=FakeElm(version="garbage"))
        with self.assertRaises(TransportError):
            link.open()

    def test_reads_coolant_end_to_end(self):
        ecm = VolvoEcm(self._open(), group=0x11, timeout=0.5)
        # read_identifier returns the value bytes after the echoed id
        self.assertEqual(ecm.read_identifier(0x0005, 0x11), bytes.fromhex("0B76"))

    def test_receive_parses_id_and_payload(self):
        link = self._open()
        link.send(volvo.REQUEST_CAN_ID, volvo.build_read(0x0005, 0x11))
        frames = list(link.receive(0.5))
        self.assertEqual(len(frames), 1)
        can_id, payload = frames[0]
        self.assertEqual(can_id, 0x00400021)
        self.assertEqual(payload[:6].hex(), "ce11e600050b")


class BtPortTest(unittest.TestCase):
    def test_plain_serial_path_is_not_bluetooth(self):
        self.assertIsNone(_looks_like_bt("/dev/rfcomm0"))
        self.assertIsNone(_looks_like_bt("COM4"))

    def test_mac_forms(self):
        self.assertEqual(_looks_like_bt("AA:BB:CC:DD:EE:FF"), ("AA:BB:CC:DD:EE:FF", 1))
        self.assertEqual(_looks_like_bt("bt:aa:bb:cc:dd:ee:ff"), ("AA:BB:CC:DD:EE:FF", 1))
        self.assertEqual(_looks_like_bt("AA:BB:CC:DD:EE:FF@2"), ("AA:BB:CC:DD:EE:FF", 2))


if __name__ == "__main__":
    unittest.main()


class _NoStnElm(FakeElm):
    """A plain ELM327 clone: no STN command set, so STP54 answers "?"."""

    def write(self, data):
        if data.decode("latin-1").strip().upper() == "STP54":
            self.sent.append("STP54")
            self._out += b"?\r\r>"
        else:
            super().write(data)


class ElmMsCanTest(unittest.TestCase):
    def test_ms_can_selects_stn_protocol_instead_of_atsp7(self):
        link = ElmCanLink("fake", serial=FakeElm(), ms_can=True)
        link.open()
        self.assertIn("STP54", link._ser.sent)
        self.assertNotIn("ATSP7", link._ser.sent)
        self.assertIn("ATCAF0", link._ser.sent)

    def test_plain_elm_fails_the_ms_can_open_cleanly(self):
        link = ElmCanLink("fake", serial=_NoStnElm(), ms_can=True)
        with self.assertRaises(TransportError):
            link.open()
        self.assertFalse(link._opened)


class SocketUrlTest(unittest.TestCase):
    def test_open_serial_accepts_a_tcp_url(self):
        """socket://host:port reaches a WiFi ELM327 or the Android Bluetooth bridge."""
        import socket
        import threading
        import time

        from volvo_diag.transport.elm_can import open_serial

        try:
            import serial  # noqa: F401
        except ImportError:
            self.skipTest("pyserial not installed")
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)

        def serve():
            conn, _ = srv.accept()
            conn.recv(16)
            conn.sendall(b"OK>")
            time.sleep(0.5)
            conn.close()

        threading.Thread(target=serve, daemon=True).start()
        port = open_serial("socket://127.0.0.1:%d" % srv.getsockname()[1], timeout=1)
        try:
            port.write(b"ATZ\r")
            self.assertEqual(port.read(3), b"OK>")
        finally:
            port.close()
            srv.close()


class ListeningElm(FakeElm):
    """An ELM327 as it behaves on a car: after a request it prints the answer at
    once but keeps listening `listen` seconds before the ">" prompt, and a
    command that arrives in that window is discarded with STOPPED."""

    def __init__(self, listen=0.15):
        super().__init__()
        self.listen = listen
        self._prompt_at = None
        self.dropped = 0

    def _release(self):
        import time
        if self._prompt_at is not None and time.monotonic() >= self._prompt_at:
            self._out += b"\r>"
            self._prompt_at = None

    def reset_input_buffer(self):
        self._release()
        self._out.clear()

    def write(self, data):
        import time
        self._release()
        cmd = data.decode("latin-1").strip().upper()
        if self._prompt_at is not None:            # still listening: abort, drop it
            self.dropped += 1
            self._prompt_at = None
            self._out += b"STOPPED\r\r>"
            return
        if cmd == "CD11A60005010000":
            self.sent.append(cmd)
            self._out += b"00 40 00 21 CE 11 E6 00 05 0B 76\r"
            self._prompt_at = time.monotonic() + self.listen
        else:
            super().write(data)

    @property
    def in_waiting(self):
        self._release()
        return len(self._out)

    def read(self, n):
        import time
        self._release()
        if not self._out:
            time.sleep(0.005)
        return super().read(n)


class PromptSyncTest(unittest.TestCase):
    def test_back_to_back_reads_wait_for_the_prompt(self):
        """A read that returns before the adapter's prompt must not make the next
        request land in the listen window (which silently drops it)."""
        elm = ListeningElm(listen=0.15)
        link = ElmCanLink("fake", serial=elm)
        link.open()
        ecm = VolvoEcm(link, group=0x11, timeout=0.05)   # shorter than the listen
        for _ in range(5):
            self.assertEqual(ecm.read_identifier(0x0005), bytes.fromhex("0B76"))
        self.assertEqual(elm.dropped, 0)


class FastElm(FakeElm):
    """Understands the response-count digit: answers and prompts at once."""

    def write(self, data):
        cmd = data.decode("latin-1").strip().upper()
        if cmd == "CD11A600050100001":
            self.sent.append(cmd)
            self._out += b"00 40 00 21 CE 11 E6 00 05 0B 76\r\r>"
        else:
            super().write(data)


class NoCountElm(FakeElm):
    """A clone without the response-count digit: an odd-length request is "?"."""

    def write(self, data):
        cmd = data.decode("latin-1").strip().upper()
        if cmd.startswith("CD") and len(cmd) % 2:
            self.sent.append(cmd)
            self._out += b"?\r\r>"
        else:
            super().write(data)


class FastModeTest(unittest.TestCase):
    def test_fast_mode_adds_the_response_count(self):
        link = ElmCanLink("fake", serial=FastElm(), fast=True)
        link.open()
        ecm = VolvoEcm(link, group=0x11, timeout=0.3)
        self.assertEqual(ecm.read_identifier(0x0005), bytes.fromhex("0B76"))
        self.assertIn("CD11A600050100001", link._ser.sent)

    def test_fast_mode_turns_itself_off_when_rejected(self):
        link = ElmCanLink("fake", serial=NoCountElm(), fast=True)
        link.open()
        ecm = VolvoEcm(link, group=0x11, timeout=0.1)
        with self.assertRaises(TransportError):
            ecm.read_identifier(0x0005)          # the rejected request is a miss
        self.assertFalse(link.fast)
        self.assertEqual(ecm.read_identifier(0x0005), bytes.fromhex("0B76"))

    def test_default_sends_plain_requests(self):
        link = ElmCanLink("fake", serial=FakeElm())
        link.open()
        VolvoEcm(link, group=0x11, timeout=0.3).read_identifier(0x0005)
        self.assertIn("CD11A60005010000", link._ser.sent)
