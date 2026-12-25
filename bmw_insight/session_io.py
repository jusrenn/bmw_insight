"""Bounded discovery and TCP contracts. The only implementation uses memory."""
from ipaddress import IPv4Address
from time import monotonic_ns
from typing import Protocol

from .discovery import DEMO_IDENTITY, DISCOVERY_PORT, IDENTIFY, Peer, Reply, resolve
from .policy import request
from .preflight import Blocked, Interface, Inventory, LAB, select
from .registry import Metric
from .simulator import Scenario, Simulator


class Discovery(Protocol):
    def inventory(self) -> Inventory: ...
    def discover(self, link: Interface, deadline: int) -> tuple[Reply, ...]: ...


class DiagnosticStream(Protocol):
    def open(self, peer: Peer, deadline: int) -> None: ...
    def remote(self) -> Peer: ...
    def exchange(self, metric: Metric, deadline: int) -> tuple[bytes, ...]: ...
    def close(self) -> None: ...


class MemoryLink(Discovery, DiagnosticStream):
    """One nonblocking simulated transaction, with no configurable target or raw send."""

    def __init__(self, scenario: Scenario):
        self._simulator = Simulator(scenario)
        self._expected = None
        self._peer = None
        self.closed = False
        self.trace = []

    def inventory(self):
        return LAB

    def _check(self, deadline):
        if self.closed:
            raise Blocked
        if monotonic_ns() >= deadline:
            raise TimeoutError

    def discover(self, link, deadline):
        self._check(deadline)
        if self._expected is not None or select(self.inventory(), link.adapter) != link:
            raise Blocked
        self.trace.append(IDENTIFY)
        source = Peer(link.adapter, IPv4Address("169.254.77.22"), DISCOVERY_PORT)
        replies = (Reply(source, DEMO_IDENTITY),)
        self._expected = resolve(link, replies)
        return replies

    def open(self, peer, deadline):
        self._check(deadline)
        if (type(peer) is not Peer or type(peer.port) is not int
                or self._peer is not None or peer != self._expected):
            raise Blocked
        self._peer = peer

    def remote(self):
        if self.closed or self._peer is None:
            raise Blocked
        return self._peer

    def exchange(self, metric, deadline):
        self._check(deadline)
        self.remote()
        wire = request(metric)
        self.trace.append(wire)
        return self._simulator.exchange(metric)

    def close(self):
        self.closed = True
        self._peer = self._expected = None
