"""There is no service, target, payload or raw frame argument."""
from .i18n import t
from types import MappingProxyType

from .registry import Metric

# Explicit independent wire images. Extending the registry cannot grant permission.
_READS = MappingProxyType({
    Metric.SOC: bytes.fromhex("00000005 0001 f4 07 22 ddbc"),
    Metric.PACK: bytes.fromhex("00000005 0001 f4 07 22 ddb4"),
    Metric.CURRENT: bytes.fromhex("00000005 0001 f4 07 22 dd69"),
    Metric.TEMPERATURE: bytes.fromhex("00000005 0001 f4 07 22 ddc0"),
})


def request(metric: Metric) -> bytes:
    if type(metric) is not Metric or metric not in _READS:
        raise PermissionError(t("Read denied"))
    return _READS[metric]
