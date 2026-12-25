"""Pure validation of an immutable simulated interface inventory. No OS probes."""
from dataclasses import dataclass
from enum import Enum
from ipaddress import IPv4Address

from .i18n import t


class Adapter(Enum):
    ETHERNET = "Simulated Ethernet"
    WIFI = "Simulated Wi-Fi"
    UNPLUGGED = "Simulated Ethernet · unplugged"


@dataclass(frozen=True)
class Interface:
    adapter: Adapter
    physical_ethernet: bool
    carrier: bool
    address: IPv4Address | None
    prefix: int = 16
    gateway: bool = False


@dataclass(frozen=True)
class Inventory:
    links: tuple[Interface, ...]
    default_route: Adapter | None
    route_revision: int


# Arbitrary, local simulation values. Never read from or applied to this machine.
LAB = Inventory((
    Interface(Adapter.WIFI, False, True, None, gateway=True),
    Interface(Adapter.ETHERNET, True, True, IPv4Address("169.254.77.21")),
    Interface(Adapter.UNPLUGGED, True, False, None),
), Adapter.WIFI, 1)


class Blocked(ValueError):
    pass


def usable(address):
    # Exclude both reserved /24s of the IPv4 link-local range.
    return (type(address) is IPv4Address and address.is_link_local
            and 0 < address.packed[2] < 255)


def select(network: Inventory, adapter: Adapter) -> Interface:
    if (type(network) is not Inventory or type(adapter) is not Adapter
            or type(network.links) is not tuple
            or any(type(link) is not Interface or type(link.adapter) is not Adapter
                   for link in network.links)
            or type(network.route_revision) is not int or network.route_revision < 0
            or network.default_route is not Adapter.WIFI or adapter is Adapter.WIFI):
        raise Blocked(t("Default route is unknown or cannot be protected."))
    links = {link.adapter: link for link in network.links}
    if (len(links) != len(network.links) or Adapter.WIFI not in links
            or links[Adapter.WIFI].carrier is not True
            or links[Adapter.WIFI].gateway is not True
            or any(item.gateway is not False for item in network.links
                   if item.adapter is not Adapter.WIFI)):
        raise Blocked(t("Interface inventory is ambiguous or incomplete."))
    link = links.get(adapter)
    if (link is None or link.physical_ethernet is not True or link.carrier is not True
            or link.gateway is not False or not usable(link.address)
            or type(link.prefix) is not int or link.prefix != 16
            or sum(item.address == link.address for item in network.links) != 1):
        raise Blocked(t("Select a connected physical Ethernet interface with a link-local address."))
    return link
