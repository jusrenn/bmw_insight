from gi.repository import Gtk


def label(text="", style=""):
    widget = Gtk.Label(label=text, xalign=0)
    if style:
        widget.add_css_class(style)
    if style in {"metric", "unknown", "record-date", "support", "headline"}:
        widget.set_wrap(True)
    return widget


def box(spacing=10, *, vertical=False, style=""):
    orientation = Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL
    widget = Gtk.Box(orientation=orientation, spacing=spacing)
    if style:
        widget.add_css_class(style)
    return widget


def spacer():
    return Gtk.Box(hexpand=True)


def paragraph(text, style="support"):
    item = label(text, style)
    item.set_wrap(True)
    item.set_max_width_chars(80)
    return item
