from dataclasses import replace
from ipaddress import IPv4Address
from time import monotonic_ns
import unittest
from unittest.mock import patch

from bmw_insight.discovery import DEMO_IDENTITY, IDENTIFY, Peer, Reply, resolve
from bmw_insight.hsfz import ProtocolError
from bmw_insight.preflight import Adapter, Blocked, LAB, select
from bmw_insight.registry import Metric
from bmw_insight.session import STEP_NS, Trial
from bmw_insight.session_io import MemoryLink
from bmw_insight.simulator import Scenario

ETH = Adapter.ETHERNET
LINK = select(LAB, ETH)
SOURCE = Peer(ETH, IPv4Address("169.254.77.22"), 6811)
REPLY = Reply(SOURCE, DEMO_IDENTITY)


class PreflightTests(unittest.TestCase):
    def test_only_eligible_link(self):
        self.assertIs(select(LAB, ETH), LINK)
        for other in (Adapter.WIFI, Adapter.UNPLUGGED, "ETHERNET", None):
            with self.assertRaises(Blocked):
                select(LAB, other)

    def test_default_route_and_inventory(self):
        for bad in (replace(LAB, default_route=None), replace(LAB, default_route=ETH),
                    replace(LAB, links=LAB.links[1:]), replace(LAB, links=LAB.links*2),
                    replace(LAB, route_revision=True), replace(LAB, links=()),
                    replace(LAB, links=(replace(LAB.links[0], carrier=False), LINK))):
            with self.assertRaises(Blocked):
                select(bad, ETH)

    def test_bad_link_never_reconfigured(self):
        for change in (dict(address=None), dict(address=IPv4Address("192.0.2.1")),
                       dict(address=IPv4Address("169.254.0.1")),
                       dict(address=IPv4Address("169.254.255.1")),
                       dict(gateway=True), dict(carrier=False), dict(physical_ethernet=False),
                       dict(prefix=24), dict(prefix=16.0), dict(carrier=1)):
            bad = replace(LINK, **change)
            network = replace(LAB, links=(LAB.links[0], bad))
            with self.assertRaises(Blocked):
                select(network, ETH)
            self.assertEqual(network.links[1], bad)


class DiscoveryTests(unittest.TestCase):
    def test_strict_synthetic_identity(self):
        self.assertEqual(IDENTIFY.hex(), "000000000011")
        self.assertEqual(resolve(LINK, (REPLY,)), replace(SOURCE, port=6801))
        for i in range(len(DEMO_IDENTITY)):
            data = bytearray(DEMO_IDENTITY)
            data[i] ^= 1
            with self.assertRaises(Blocked):
                resolve(LINK, (replace(REPLY, frame=bytes(data)),))
        for bad in [DEMO_IDENTITY[:-1], DEMO_IDENTITY+b"x", bytearray(DEMO_IDENTITY)]:
            with self.assertRaises(Blocked):
                resolve(LINK, (replace(REPLY, frame=bad),))

    def test_ambiguous_peer_or_misrouting(self):
        for bad in [(), (REPLY, REPLY), (None,), [REPLY]]:
            with self.assertRaises(Blocked):
                resolve(LINK, bad)
        for change in (dict(port=6801), dict(port=6811.0), dict(adapter=Adapter.WIFI),
                       dict(address=LINK.address), dict(address=IPv4Address("127.0.0.1")),
                       dict(address=IPv4Address("169.254.255.255"))):
            with self.assertRaises(Blocked):
                resolve(LINK, (Reply(replace(SOURCE, **change), DEMO_IDENTITY),))


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.trial = Trial(ETH, Scenario.REPLAY)
        self.io = self.trial._io

    def test_exact_trace_and_single_use(self):
        result = self.trial.run(approved=True)
        self.assertEqual([data.hex() for _, data in result],
                         ["028a00000000", "7d00", "ffffff06", "08980960000000"])
        expected = ["000000000011"] + ["000000050001f40722" + did
                                      for did in ("ddbc", "ddb4", "dd69", "ddc0")]
        self.assertEqual([frame.hex() for frame in self.io.trace], expected)
        self.assertTrue(self.io.closed)
        with self.assertRaises(Blocked):
            self.trial.run(approved=True)
        with self.assertRaises(Blocked):
            self.io.remote()
        self.assertIs(self.io.inventory(), LAB)

    def test_no_implicit_or_reusable_approval(self):
        for value in [False, 1, None, "yes", DEMO_IDENTITY, object()]:
            trial = Trial(ETH, Scenario.REPLAY)
            with self.assertRaises(Blocked):
                trial.run(approved=value)
            with self.assertRaises(Blocked):
                trial.run(approved=True)
            self.assertEqual(trial._io.trace, [])
            self.assertTrue(trial._io.closed)
        with self.assertRaises(Blocked):
            self.trial.run()

    def test_cancel_before_or_during(self):
        self.trial.cancel()
        with self.assertRaises(Blocked):
            self.trial.run(approved=True)
        self.assertFalse(self.io.trace)
        second = Trial(ETH, Scenario.REPLAY)
        exchange = second._io.exchange

        def cancel(*args):
            reply = exchange(*args)
            second.cancel()
            return reply

        with patch.object(second._io, "exchange", side_effect=cancel):
            with self.assertRaises(Blocked):
                second.run(approved=True)
        self.assertEqual(len(second._io.trace), 2)
        self.assertTrue(second._io.closed)

    def test_no_retry_or_partial_success(self):
        for mode, exc in [(Scenario.TIMEOUT, TimeoutError), (Scenario.DISCONNECT, ConnectionError),
                          (Scenario.REJECT, ProtocolError)]:
            trial = Trial(ETH, mode)
            with self.assertRaises(exc):
                trial.run(approved=True)
            self.assertTrue(trial._io.closed)
            self.assertEqual(len(trial._io.trace), 2)
            with self.assertRaises(Blocked):
                trial.run(approved=True)

    def test_route_change_before_start(self):
        with patch.object(self.io, "inventory", return_value=replace(LAB, route_revision=2)):
            with self.assertRaises(Blocked):
                self.trial.run(approved=True)
        self.assertEqual(self.io.trace, [])
        self.assertTrue(self.io.closed)

    def test_link_drift_after_first_read(self):
        def network():
            return LAB if len(self.io.trace) <= 1 else replace(LAB, default_route=ETH)

        with patch.object(self.io, "inventory", side_effect=network):
            with self.assertRaises(Blocked):
                self.trial.run(approved=True)
        self.assertEqual(len(self.io.trace), 2)
        self.assertTrue(self.io.closed)

    def test_bad_discovery_prevents_open(self):
        with patch.object(self.io, "discover", return_value=(REPLY, REPLY)), patch.object(
                self.io, "open") as opened:
            with self.assertRaises(Blocked):
                self.trial.run(approved=True)
            opened.assert_not_called()
        self.assertTrue(self.io.closed)

    def test_remote_change(self):
        remote = self.io.remote

        def swap():
            peer = remote()
            return replace(peer, port=6802) if len(self.io.trace) > 1 else peer

        with patch.object(self.io, "remote", side_effect=swap):
            with self.assertRaises(Blocked):
                self.trial.run(approved=True)
        self.assertEqual(len(self.io.trace), 2)
        self.assertTrue(self.io.closed)

    def test_malformed_second_reply_aborts(self):
        exchange = self.io.exchange

        def bad(metric, deadline):
            result = exchange(metric, deadline)
            return result if metric is Metric.SOC else result[:-1]

        with patch.object(self.io, "exchange", side_effect=bad):
            with self.assertRaises(ProtocolError):
                self.trial.run(approved=True)
        self.assertEqual(len(self.io.trace), 3)
        self.assertTrue(self.io.closed)

    def test_time_limits_without_sleep(self):
        for latency, calls in [(STEP_NS, 1), (STEP_NS * 9 // 10, 6)]:
            now = 1
            trial = Trial(ETH, Scenario.REPLAY)

            def delay(fn):
                def wrapped(*args):
                    nonlocal now
                    value = fn(*args)
                    now += latency
                    return value
                return wrapped

            io = trial._io
            io.open = delay(io.open)
            io.discover = delay(io.discover)
            io.exchange = delay(io.exchange)
            with patch("bmw_insight.session.monotonic_ns", lambda: now), patch(
                    "bmw_insight.session_io.monotonic_ns", lambda: now):
                with self.assertRaises(TimeoutError):
                    trial.run(approved=True)
            self.assertTrue(io.closed)
            self.assertEqual(len(io.trace), calls if calls == 1 else calls - 1)

    def test_no_second_endpoint_or_raw_input(self):
        io = MemoryLink(Scenario.REPLAY)
        deadline = monotonic_ns() + STEP_NS
        with self.assertRaises(Blocked):
            io.exchange(Metric.SOC, deadline)
        peer = resolve(LINK, io.discover(LINK, deadline))
        with self.assertRaises(Blocked):
            io.open(replace(peer, port=6802), deadline)
        io.open(peer, deadline)
        with self.assertRaises(Blocked):
            io.open(peer, deadline)
        for bad in (None, True, b"\x22\xdd\xbc", "SOC", 0xddbc):
            with self.assertRaises(PermissionError):
                io.exchange(bad, deadline)
        self.assertEqual(io.trace, [IDENTIFY])
        io.close()

    def test_cleanup_failure_blocks_result(self):
        with patch.object(self.io, "close"):
            with self.assertRaises(Blocked):
                self.trial.run(approved=True)
