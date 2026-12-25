"""Synthetic demo reads. The separate connection rehearsal uses session_io."""
from .parser import response
from .policy import request
from .registry import Metric
from .simulator import Simulator


def read(simulator: Simulator, metric: Metric) -> bytes:
    request(metric)  # Deny before dispatch, including for unexpected argument types.
    return response(metric, simulator.exchange(metric))
