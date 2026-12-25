from gi.repository import Gtk

from .catalog import Support, catalog
from .i18n import t
from .presentation import SOURCE
from .systems import CATEGORIES, coverage
from .widgets import box, label, spacer, paragraph


def heading(name):
    body = box(12, vertical=True, style="content")
    body.append(label(t(name), "headline"))
    body.append(paragraph("DEMO   /   " + t(SOURCE)))
    return body


def expandable(text):
    detail = Gtk.Expander(label=t("Technical details"))
    detail.set_child(paragraph(text))
    return detail


class FaultsView:
    STATES = (None, "Read rejected", "Not read")

    def __init__(self):
        self.body = heading("Fault and event records")
        self.body.append(label(t("Fault status unknown"), "unknown"))
        self.body.append(paragraph(t("These are coverage notes. No fault codes, event records or severity ratings were obtained.")))
        toolbar = box(style="toolbar-panel")
        self.query = Gtk.SearchEntry(hexpand=True, placeholder_text=t("Search systems"))
        self.filter = Gtk.DropDown.new_from_strings([t(s or "All statuses") for s in self.STATES])
        toolbar.append(self.query)
        toolbar.append(self.filter)
        self.body.append(toolbar)
        self.items = box(10, vertical=True)
        scroll = Gtk.ScrolledWindow(vexpand=True, min_content_height=160)
        scroll.set_child(self.items)
        self.body.append(scroll)
        self.query.connect("changed", self.update)
        self.filter.connect("notify::selected", self.update)
        self.update()

    def update(self, *_):
        while child := self.items.get_first_child():
            self.items.remove(child)
        self.rows = coverage(self.query.get_text(), self.STATES[self.filter.get_selected()])
        if not self.rows:
            self.items.append(label(t("No matching systems"), "support"))
        for row in self.rows:
            card = box(6, vertical=True, style="tile")
            head = box()
            head.append(label(t(row.system), "metric"))
            head.append(spacer())
            head.append(label(t(row.state), "support"))
            card.append(head)
            card.append(paragraph(t(row.reason)))
            card.append(expandable(t(row.evidence) + "\n" + t("Code, status, time, mileage and freeze frame unavailable.")))
            self.items.append(card)


def category_page(page):
    title, groups = CATEGORIES[page]
    scroll = Gtk.ScrolledWindow()
    body = heading(title)
    scroll.set_child(body)
    if page == "equipment":
        body.append(paragraph(t("Vehicle options were not read. Installed equipment and option codes are unknown.")))
    elif page == "vehicle":
        body.append(paragraph(t("Fictional vehicle")))
    else:
        body.append(paragraph(t("No verified samples or history chart for this category. Units are targets only.")))
    entries = catalog()
    for group in groups:
        card = box(9, vertical=True, style="tile")
        card.append(label(t(group), "metric"))
        for field in entries:
            if field.group != group:
                continue
            row = box()
            unit = "" if page in ("equipment", "vehicle") else "   ·   " + t(field.unit)
            row.append(label(t(field.name) + unit))
            row.append(spacer())
            if field.support is Support.PROFILE:
                row.append(label(field.value, "notice"))
            elif field.support is Support.REJECTED:
                row.append(label(t("Read rejected"), "support"))
            else:
                row.append(label(t("Not read"), "support"))
            card.append(row)
            if field.support is Support.REJECTED:
                card.append(expandable(field.source + " · " + field.confidence))
        if group == "Vehicle":
            card.append(paragraph(t("Synthetic data") + "   ·   " + t("No measurement")))
        else:
            card.append(paragraph(t("No verified source") + "   ·   " + t("No measurement time")))
        body.append(card)
    return scroll
