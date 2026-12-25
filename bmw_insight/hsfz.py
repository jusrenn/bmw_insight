"""Bounded framing for one finite in-memory transaction."""
from .i18n import t
from collections.abc import Iterable, Iterator
from struct import Struct

HEADER = Struct(">IH")
MAX_BODY = 4096
MAX_FRAMES = 6
MAX_BYTES = MAX_FRAMES * (MAX_BODY + HEADER.size)


class ProtocolError(ValueError):
    pass


def frames(chunks: Iterable[bytes]) -> Iterator[tuple[int, bytes]]:
    buffer = bytearray()
    total = count = 0
    for chunk in chunks:
        if type(chunk) is not bytes or not chunk:
            raise ProtocolError(t("Stream interrupted"))
        total += len(chunk)
        if total > MAX_BYTES:
            raise ProtocolError(t("Stream limit exceeded"))
        buffer.extend(chunk)
        while len(buffer) >= HEADER.size:
            length, kind = HEADER.unpack_from(buffer)
            if kind not in (1, 2) or not 2 <= length <= MAX_BODY:
                raise ProtocolError(t("Invalid HSFZ header"))
            end = HEADER.size + length
            if len(buffer) < end:
                break
            count += 1
            if count > MAX_FRAMES:
                raise ProtocolError(t("Frame limit exceeded"))
            yield kind, bytes(buffer[HEADER.size:end])
            del buffer[:end]
    if buffer or not count:
        raise ProtocolError(t("Incomplete response"))
