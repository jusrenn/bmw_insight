"""A vehicle overview showing evidence rather than a computed health score."""
from gi.repository import Gtk

from .i18n import t
from .presentation import SOURCE
from .widgets import box, label, spacer


class Overview:
    def __init__(self, navigate):
        self.body = Gtk.ScrolledWindow()
        body = box(14, vertical=True, style="content")
        self.body.set_child(body)
        title = box()
        self.title = label(t("Vehicle health"), "headline")
        title.append(self.title)
        title.append(spacer())
        badge = label(t("DEMO   /   OFFLINE"), "pill")
        badge.add_css_class("observed")
        badge.set_valign(Gtk.Align.CENTER)
        title.append(badge)
        body.append(title)
        body.append(label(t("Synthetic vehicle demo") + "   ·   Demo PHEV   /   Lab A", "metric"))
        body.append(label(t(SOURCE), "support"))
        cards = Gtk.Grid(column_homogeneous=True, column_spacing=12, row_spacing=12)
        body.append(cards)
        self.links = {}
        for i, (page, title, state, note) in enumerate((
            ("faults", "Fault and event records", "Fault status unknown",
             "The count request was rejected. No SME or DME fault list is available."),
            ("hv", "High-voltage battery · SoH / SOCE", "Not measured",
             "Charge level cannot establish battery health or usable capacity."),
            ("electrical", "12 V · Electrical health", "Not measured",
             "The voltage request was rejected. Other batteries are unverified."),
            ("hv", "Synthetic session", "Sample A", "Four illustrative measurements. No vehicle is connected."),
        )):
            button = Gtk.Button()
            button.add_css_class("card-link")
            card = box(7, vertical=True)
            head = box()
            head.append(label(t(title), "metric"))
            head.append(spacer())
            head.append(label("›", "notice"))
            card.append(head)
            card.append(label(t(state), "unknown" if i != 3 else "record-date"))
            detail = label(t(note), "support")
            detail.set_wrap(True)
            detail.set_max_width_chars(38)
            card.append(detail)
            button.set_child(card)
            button.connect("clicked", lambda _, target=page: navigate(target))
            self.links[page if i != 3 else "last"] = button
            cards.attach(button, i % 2, i // 2, 1, 1)
        body.append(label(t("Systems without verified health data"), "metric"))
        grid = Gtk.Grid(column_homogeneous=True, column_spacing=10, row_spacing=8)
        body.append(grid)
        for i, (page, title) in enumerate((
                ("power", "Engine / Transmission"), ("chassis", "Chassis / Safety"),
                ("charge", "Charging"), ("service", "Service"), ("equipment", "Equipment"),
                ("catalog", "Other measurements"))):
            button = Gtk.Button()
            button.add_css_class("card-link")
            row = box(6)
            row.append(label(t(title)))
            row.append(spacer())
            row.append(label(t("Not read") + "   ›", "support"))
            button.set_child(row)
            button.connect("clicked", lambda _, target=page: navigate(target))
            grid.attach(button, i % 2, i // 2, 1, 1)
            self.links[page] = button
        self.status = label(style="support")
        body.append(self.status)

    def update(self, snapshot):
        self.status.set_label(t("Selected replay") + "   ·   " + snapshot.summary)
