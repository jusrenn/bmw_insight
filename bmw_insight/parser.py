"""Strict correlation of SME replies. NRCs are protocol states, never DTCs."""
from .i18n import t
from collections.abc import Iterable

from .hsfz import ProtocolError, frames
from .policy import request
from .registry import Metric, decode


class Rejection(ProtocolError):
    def __init__(self, code: int):
        self.code = code
        super().__init__(t("Read rejected (NRC {code:02X})").format(code=code))


def response(metric: Metric, chunks: Iterable[bytes]) -> bytes:
    expected = request(metric)
    ack = False
    pending = 0
    result = None
    for kind, body in frames(chunks):
        if result is not None:
            raise ProtocolError(t("Data after final response"))
        if kind == 2:
            # The demo models one ACK echo of the original request body.
            if ack or pending or body != expected[6:]:
                raise ProtocolError(t("ACK mismatch"))
            ack = True
            continue
        if body[:2] != b"\x07\xf4":
            raise ProtocolError(t("Address mismatch"))
        uds = body[2:]
        if len(uds) == 3 and uds[:2] == b"\x7f\x22":
            if uds[2] != 0x78:
                raise Rejection(uds[2])
            pending += 1
            if pending > 3:
                raise ProtocolError(t("Pending limit exceeded"))
            continue
        if uds[:3] != b"\x62" + expected[-2:]:
            raise ProtocolError(t("Service or data identifier mismatch"))
        result = uds[3:]
        decode(metric, result)
    if result is None:
        raise ProtocolError(t("Missing final response"))
    return result
