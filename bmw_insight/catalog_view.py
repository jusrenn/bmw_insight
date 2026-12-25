"""Search and history views with no connection controls."""
from gi.repository import Gtk

from .i18n import t
from .catalog import Support, catalog, search, soc_sample
from .registry import Metric, PROFILE, decode
from .storage import ERRORS
from .systems_view import expandable
from .widgets import box, label, spacer


class CatalogView:
    def __init__(self, history):
        self.history = history
        self.body = box(12, vertical=True, style="content")
        self.title = label(style="metric")
        self.body.append(self.title)
        self.body.append(label(t("Units for unavailable fields are targets only. An NRC is not a fault code."), "support"))
        controls = box(style="toolbar-panel")
        self.query = Gtk.SearchEntry(hexpand=True, placeholder_text=t("Search by field, source or unit"))
        controls.append(self.query)
        self.filter = Gtk.DropDown.new_from_strings([t("All statuses"), *(t(s.value) for s in Support)])
        controls.append(self.filter)
        self.export = Gtk.Button(label=t("Export selection"))
        self.export.add_css_class("primary")
        self.export.connect("clicked", self.export_csv)
        controls.append(self.export)
        self.body.append(controls)
        self.message = label(style="notice")
        self.message.set_selectable(True)
        self.body.append(self.message)
        self.listing = box(8, vertical=True)
        scroll = Gtk.ScrolledWindow(vexpand=True, min_content_height=180)
        scroll.set_child(self.listing)
        self.body.append(scroll)
        self.groups = list(dict.fromkeys(row.group for row in catalog()))
        self.group = Gtk.DropDown.new_from_strings([t("All categories"), *(t(g) for g in self.groups)])
        controls.insert_child_after(self.group, self.query)
        self.group.connect("notify::selected", self.update)
        self.query.connect("changed", self.update)
        self.filter.connect("notify::selected", self.update)

    def set_snapshot(self, snapshot):
        self.snapshot = snapshot
        self.title.set_label(f"DEMO   /   {snapshot.summary}   ·   " + t("Replay   ") + snapshot.local_time)
        self.update()

    def update(self, *_):
        selected = [None, *Support][self.filter.get_selected()]
        self.rows = search(catalog(self.snapshot), self.query.get_text(), selected)
        if self.group.get_selected():
            group = self.groups[self.group.get_selected()-1]
            self.rows = tuple(row for row in self.rows if row.group == group)
        while child := self.listing.get_first_child():
            self.listing.remove(child)
        self.message.set_label(t("Fields shown") + f"  {len(self.rows)}" if self.rows else t("No matching fields"))
        self.export.set_sensitive(bool(self.rows))
        for row in self.rows:
            card = box(4, vertical=True, style="tile")
            heading = box()
            heading.append(label(f"{t(row.group)}   /   {t(row.name)}", "metric"))
            heading.append(spacer())
            style = "notice" if row.support in (Support.SAMPLE, Support.PROFILE) else "support"
            heading.append(label(t(row.value), style))
            card.append(heading)
            card.append(label(f"{t(row.support.value)}   ·   {t(row.unit)}   ·   {t(row.timestamp)}", "support"))
            if row.support is Support.SAMPLE:
                card.append(label(row.confidence, "support"))
            card.append(expandable("   ·   ".join((t(row.source), t(row.protocol),
                                                     t(row.ecu), t(row.confidence)))))
            self.listing.append(card)

    def export_csv(self, _button):
        try:
            path = self.history.export_catalog(self.snapshot, self.rows)
        except ERRORS:
            self.message.set_label(t("Catalog export failed."))
        else:
            self.message.set_label(t("Saved   ·   .synthetic/") + path.name)


class HistoryView:
    def __init__(self):
        self.body = box(16, vertical=True, style="content")
        self.body.append(label("DEMO   /   " + t("Session history"), "headline"))
        self.body.append(label(t("Distinct source measurements in the last 50 replays"), "support"))
        self.chart = box(10, vertical=True, style="tile")
        self.body.append(self.chart)
        self.body.append(label(t("One measurement cannot establish a trend or battery health."), "support"))
        self.body.append(label(t("Replay log   /   Most recent first"), "metric"))
        self.log = box(8, vertical=True)
        scroll = Gtk.ScrolledWindow(vexpand=True, min_content_height=150)
        scroll.set_child(self.log)
        self.body.append(scroll)

    def refresh(self, history):
        for widget in (self.log, self.chart):
            while child := widget.get_first_child():
                widget.remove(child)
        sample = soc_sample(history)
        if sample:
            percent = float(decode(Metric.SOC, sample.data)[0])
            self.chart.append(label(t("Sample A    ·    SoC   ") + sample.display, "metric"))
            self.chart.append(Gtk.ProgressBar(fraction=percent / 100))
            axis = box()
            axis.append(label(t("0%"), "support"))
            axis.append(spacer())
            axis.append(label(t("100%"), "support"))
            self.chart.append(axis)
            record = next(s for s in history if sample in s.readings)
            for item in record.readings:
                if item.metric is Metric.SOC:
                    continue
                field = PROFILE[item.metric]
                line = box()
                line.append(label(t(field.title), "metric"))
                line.append(spacer())
                line.append(label(t(field.confidence), "support"))
                line.append(label(item.display, "metric"))
                self.chart.append(line)
        else:
            self.chart.append(label(t("No saved charge measurement"), "support"))
        for snapshot in history:
            row = box(style="info")
            row.append(label(snapshot.local_time, "support"))
            row.append(spacer())
            row.append(label(snapshot.summary, "metric"))
            self.log.append(row)
        if not history:
            self.log.append(label(t("Select Replay and save under HV Battery to add a record."), "support"))
