from dataclasses import replace
import unittest
from unittest.mock import patch

from bmw_insight.preflight import Adapter, Blocked, LAB, select
from bmw_insight.session import Trial, STEP_NS
from bmw_insight.simulator import Scenario


class StreamGuard(unittest.TestCase):
    def test_gateway_conflict(self):
        wifi, eth, spare = LAB.links
        for links in ((replace(wifi, gateway=False), eth, spare),
                      (wifi, eth, replace(spare, gateway=True))):
            with self.assertRaises(Blocked):
                select(replace(LAB, links=links), Adapter.ETHERNET)

    def test_interrupted_stream(self):
        for action in ("cancel", "route", "deadline", "peer"):
            with self.subTest(action=action):
                trial = Trial(Adapter.ETHERNET, Scenario.REPLAY)
                link = trial._io
                send = link.exchange
                clock = [1]

                def interrupt(metric, deadline):
                    chunks = send(metric, deadline)
                    yield chunks[0][:1]
                    if action == "cancel":
                        trial.cancel()
                    elif action == "route":
                        link.inventory = lambda: replace(LAB, route_revision=2)
                    elif action == "peer":
                        link._peer = replace(link._peer, port=1)
                    else:
                        clock[0] += STEP_NS
                    yield b"x"
                    self.fail("read continued after guard failed")

                link.exchange = interrupt
                with patch("bmw_insight.session.monotonic_ns", lambda: clock[0]), patch(
                        "bmw_insight.session_io.monotonic_ns", lambda: clock[0]):
                    with self.assertRaises(TimeoutError if action == "deadline" else Blocked):
                        trial.run(approved=True)
                self.assertTrue(link.closed)
                self.assertEqual(len(link.trace), 2)

    def test_fragment_budget(self):
        trial = Trial(Adapter.ETHERNET, Scenario.REPLAY)
        with patch.object(trial, "_guard"):
            self.assertEqual(len(list(trial._bounded_chunks([b"x"]*64, 0, None))), 64)
            with self.assertRaises(Blocked):
                list(trial._bounded_chunks([b"x"]*65, 0, None))
