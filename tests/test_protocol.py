from itertools import repeat
from unittest import TestCase
from unittest.mock import patch

from bmw_insight.hsfz import HEADER, MAX_BYTES, ProtocolError, frames
from bmw_insight.parser import Rejection, response
from bmw_insight.registry import InvalidReading, Metric
from bmw_insight.simulator import Scenario, Simulator
from bmw_insight.transport import read

KEY = Metric.PACK
ACK = bytes.fromhex("00000005 0002 f40722ddb4")
PENDING = bytes.fromhex("00000005 0001 07f47f2278")
GOOD = bytes.fromhex("00000007 0001 07f462ddb47d00")


class StreamTests(TestCase):
    def test_fragmentation(self):
        full = ACK + PENDING * 3 + GOOD
        for size in range(1, len(full) + 1):
            chunks = (full[i:i+size] for i in range(0, len(full), size))
            self.assertEqual(response(KEY, chunks), bytes.fromhex("7d00"))
        self.assertEqual(response(KEY, [GOOD]), bytes.fromhex("7d00"))

    def test_all_truncations(self):
        for i in range(len(GOOD)):
            with self.assertRaises(ProtocolError):
                response(KEY, [GOOD[:i]])

    def test_limits(self):
        for stream in [[], [b""], [None], [b"x" * (MAX_BYTES + 1)],
                       [HEADER.pack(4097, 1)], [HEADER.pack(1, 2)], [HEADER.pack(2, 17)],
                       repeat(ACK)]:
            with self.assertRaises(ProtocolError):
                list(frames(stream))
        self.assertEqual(list(frames([HEADER.pack(4096, 1) + bytes(4096)])),
                         [(1, bytes(4096))])

    def test_wrong_address_type_sid_did_and_ack(self):
        for original, indices in [(GOOD, range(5, 11)), (ACK + GOOD, range(6, 11)),
                                  (PENDING + GOOD, range(6, 10))]:
            for i in indices:
                bad = bytearray(original)
                bad[i] ^= 1
                with self.assertRaises(ProtocolError):
                    response(KEY, [bytes(bad)])

    def test_extra_or_incomplete_transactions(self):
        for wire in [ACK, PENDING, PENDING*4 + GOOD, ACK*2 + GOOD, GOOD*2,
                     PENDING + ACK + GOOD, GOOD + b"x", GOOD + ACK,
                     bytes.fromhex("00000006 0001 07f47f227800")]:
            with self.assertRaises(ProtocolError):
                response(KEY, [wire])

    def test_bad_payload(self):
        for data in [b"", b"x", b"xyz", b"\xff\xff"]:
            with self.assertRaises(InvalidReading):
                response(KEY, [HEADER.pack(5+len(data), 1) + GOOD[6:11] + data])

    def test_nrc_never_a_measurement(self):
        for nrc in [0x31, 0x12, 0]:
            with self.assertRaises(Rejection) as raised:
                response(KEY, [PENDING[:-1] + bytes([nrc])])
            self.assertEqual(raised.exception.code, nrc)
        with self.assertRaises(ProtocolError):
            response(KEY, [bytes.fromhex("00000005 0001 07f47f1911")])


class TransportTests(TestCase):
    def test_refused_before_dispatch(self):
        simulator = Simulator(Scenario.REPLAY)
        with patch.object(simulator, "exchange") as sink:
            for service in range(256):
                with self.assertRaises(PermissionError):
                    read(simulator, bytes([service, 0xdd, 0xb4]))
            for did in range(65536):
                with self.assertRaises(PermissionError):
                    read(simulator, did)
            sink.assert_not_called()

    def test_only_memory(self):
        with patch("socket.socket", side_effect=AssertionError) as sock:
            for key in Metric:
                self.assertIsInstance(read(Simulator(Scenario.REPLAY), key), bytes)
            for scenario, error in [(Scenario.TIMEOUT, TimeoutError),
                                    (Scenario.DISCONNECT, ConnectionError),
                                    (Scenario.REJECT, Rejection)]:
                with self.assertRaises(error):
                    read(Simulator(scenario), KEY)
            sock.assert_not_called()
