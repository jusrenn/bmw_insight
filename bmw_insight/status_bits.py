"""UDS status observations, independent from OEM code meanings."""
from .i18n import t

FILTERS = (1, 0, 4, 8, 0x50, 0xff)
LABELS = ("TestFailed", "Control units", "Pending bit", "Confirmed bit", "Incomplete test", "All status rows")


def flags(value):
    if type(value) is not int or not 0 <= value <= 255:
        raise ValueError
    return tuple(t(text) for bit, text in enumerate((
        "TestFailed", "Failed this cycle", "Pending bit", "Confirmed bit",
        "Incomplete since clear", "Failed since clear", "Incomplete this cycle",
        "Warning requested")) if value & (1 << bit))


def matches(value, index):
    return bool(value & FILTERS[index]) if index not in (1, 5) else index == 5


def meaning(ecu, variant, code, verified):
    # No wildcard or cross-variant matches, no bundled manufacturer definitions.
    if variant and (ecu, variant, code) in verified:
        explanation, source = verified[ecu, variant, code]
        if explanation and source:
            return t(explanation) + " · " + source
    return t("Unknown · no verified variant dictionary")


def count_status(record, mask, ecu=None):
    targets = record["dtcs"] if ecu is None else (ecu,)
    if not targets or any(not record["masks"][addr] & mask for addr in targets):
        return None
    return sum(bool(flags & mask) for addr in targets for _, flags in record["dtcs"][addr])
