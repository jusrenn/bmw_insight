"""A one-use, simulation-only connection workflow. No runtime backend selection."""
from threading import Lock
from time import monotonic_ns

from .discovery import Peer, resolve
from .i18n import t
from .parser import response
from .policy import request
from .preflight import Adapter, Blocked, select
from .registry import Metric
from .session_io import MemoryLink
from .simulator import Scenario

STEP_NS = 1_000_000_000
TOTAL_NS = 5 * STEP_NS
READS = (Metric.SOC, Metric.PACK, Metric.CURRENT, Metric.TEMPERATURE)


class Trial:
    def __init__(self, adapter: Adapter, scenario: Scenario):
        self._io = MemoryLink(scenario)
        self._network = self._io.inventory()
        try:
            self._link = select(self._network, adapter)
        except Blocked:
            self._io.close()
            raise
        self._used = Lock()
        self._cancelled = False

    def cancel(self):
        self._cancelled = True
        self._io.close()

    def _guard(self, deadline, peer=None):
        if self._cancelled or self._io.closed:
            raise Blocked(t("Simulation cancelled."))
        current = self._io.inventory()
        if (select(current, self._link.adapter) != self._link or current != self._network):
            raise Blocked(t("Interface or default route changed."))
        if peer is not None:
            remote = self._io.remote()
            if type(remote) is not Peer or type(remote.port) is not int or remote != peer:
                raise Blocked(t("Endpoint changed."))
        if monotonic_ns() >= deadline:
            raise TimeoutError

    def _bounded_chunks(self, chunks, deadline, peer):
        # The simulator is nonblocking. Check both sides of each fragment.
        iterator = iter(chunks)
        for _ in range(65):
            self._guard(deadline, peer)
            try:
                chunk = next(iterator)
            except StopIteration:
                return
            self._guard(deadline, peer)
            if _ == 64:
                raise Blocked(t("Stream limit exceeded"))
            yield chunk

    def run(self, *, approved: bool = False) -> tuple[tuple[Metric, bytes], ...]:
        # Never release this latch. Denial, failure and success all consume the trial.
        if not self._used.acquire(blocking=False):
            raise Blocked(t("A new simulation requires fresh approval."))
        try:
            if approved is not True:
                raise Blocked(t("Approve one simulated session first."))
            end = monotonic_ns() + TOTAL_NS
            self._guard(end)
            deadline = min(end, monotonic_ns() + STEP_NS)
            replies = self._io.discover(self._link, deadline)
            self._guard(deadline)
            peer = resolve(self._link, replies)
            self._guard(end)
            deadline = min(end, monotonic_ns() + STEP_NS)
            self._io.open(peer, deadline)
            self._guard(deadline, peer)
            readings = []
            for metric in READS:
                self._guard(end, peer)
                request(metric)
                deadline = min(end, monotonic_ns() + STEP_NS)
                chunks = self._io.exchange(metric, deadline)
                self._guard(deadline, peer)
                payload = response(metric, self._bounded_chunks(chunks, deadline, peer))
                self._guard(deadline, peer)
                readings.append((metric, payload))
        finally:
            self._io.close()
        if (not self._io.closed or self._io.inventory() != self._network
                or self._cancelled or monotonic_ns() >= end):
            raise Blocked(t("Simulation could not finish safely."))
        return tuple(readings)
