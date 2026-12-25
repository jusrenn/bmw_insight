"""A deliberately synthetic HSFZ discovery profile, with no vehicle identity."""
from dataclasses import dataclass
from ipaddress import IPv4Address

from .hsfz import HEADER
from .i18n import t
from .preflight import Adapter, Blocked, Interface, usable

DISCOVERY_PORT = 6811
DIAGNOSTIC_PORT = 6801
IDENTIFY = HEADER.pack(0, 0x11)
# Only the marker and body size are known. No personal or opaque bytes accepted.
DEMO_IDENTITY = HEADER.pack(50, 0x11) + b"BMWVIN" + bytes(44)


@dataclass(frozen=True)
class Peer:
    adapter: Adapter
    address: IPv4Address
    port: int


@dataclass(frozen=True)
class Reply:
    source: Peer
    frame: bytes


def resolve(link: Interface, replies: tuple[Reply, ...]) -> Peer:
    if type(replies) is not tuple or len(replies) != 1 or type(replies[0]) is not Reply:
        raise Blocked(t("Expected exactly one simulated gateway."))
    reply = replies[0]
    peer = reply.source
    if (type(peer) is not Peer or peer.adapter is not link.adapter
            or type(peer.port) is not int or peer.port != DISCOVERY_PORT
            or not usable(peer.address) or peer.address == link.address
            or type(reply.frame) is not bytes or reply.frame != DEMO_IDENTITY):
        raise Blocked(t("Invalid discovery response."))
    return Peer(link.adapter, peer.address, DIAGNOSTIC_PORT)
