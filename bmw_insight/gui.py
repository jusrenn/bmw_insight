"""GTK 4 desktop view. Opening a preview never appends a history row."""
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from .i18n import t
from . import APP_NAME, DISCLAIMER, i18n, __version__
from .catalog_view import CatalogView, HistoryView
from .widgets import box, label, spacer
from .presentation import FAULTS, SOURCE, UNKNOWN, details
from .registry import PROFILE, Metric, decode
from .simulator import Scenario
from .snapshot import State, capture
from .storage import ERRORS
from .overview import Overview
from .systems import CATEGORIES
from .systems_view import FaultsView, category_page
from .trial_view import TrialPanel


class Tile:
    def __init__(self, metric):
        self.body = box(6, vertical=True, style="tile")
        row = box()
        row.append(label(t(PROFILE[metric].title), "metric"))
        row.append(spacer())
        self.badge = label()
        row.append(self.badge)
        self.body.append(row)
        self.value = label(style="number")
        self.body.append(self.value)
        self.note = label(style="support")
        self.note.set_wrap(True)
        self.body.append(self.note)

    def update(self, item):
        status, note = details(item)
        self.badge.set_label(status)
        ok = item.state is State.OK
        color = "observed" if item.metric is Metric.SOC else "candidate"
        self.badge.set_css_classes(["pill", color if ok else "missing"])
        self.value.set_label(item.display)
        self.note.set_label(note)


class Dashboard:
    def __init__(self, history):
        self.history = history
        self.window = Gtk.Window(title=APP_NAME + t(" · Offline demo"))
        self.window.set_default_size(1130, 780)
        self.window.add_css_class("bmw-insight")
        bar = Gtk.HeaderBar()
        icon = Gtk.Image.new_from_file(str(Path(__file__).with_name("bmw-insight.svg")))
        icon.set_pixel_size(28)
        bar.pack_start(icon)
        bar.pack_start(label(APP_NAME, "brand"))
        self.root = Gtk.Stack()
        self.window.set_child(self.root)
        self.pages = Gtk.Stack()
        bar.set_title_widget(label("Demo PHEV   /   Lab A", "support"))
        self.home = Gtk.Button(label=t("Home"))
        self.home.connect("clicked", lambda *_: self.navigate("home"))
        bar.pack_start(self.home)
        self.settings = Gtk.Button(label=t("Settings"))
        self.settings.connect("clicked", lambda *_: self.navigate("settings"))
        bar.pack_end(self.settings)
        self.window.set_titlebar(bar)

        landing = box(18, vertical=True, style="landing")
        landing.set_valign(Gtk.Align.CENTER)
        landing.set_halign(Gtk.Align.CENTER)
        landing.append(label(t("PERSONAL DIAGNOSTICS   /   OFFLINE"), "notice"))
        landing.append(label(APP_NAME, "hero"))
        landing.append(label(t(DISCLAIMER), "support"))
        buttons = box(14)
        buttons.set_homogeneous(True)
        self.connect = Gtk.Button(label=t("Connect to Vehicle"))
        self.connect.connect("clicked", lambda *_: self.navigate("safety"))
        buttons.append(self.connect)
        self.demo = Gtk.Button(label=t("Demo Mode"))
        self.demo.add_css_class("primary")
        self.demo.connect("clicked", self.open_demo)
        buttons.append(self.demo)
        landing.append(buttons)
        landing.append(label(t("Vehicle access is disabled. Demo Mode uses synthetic data."), "support"))
        self.root.add_named(landing, "home")

        safety = box(16, vertical=True, style="content")
        safety.set_valign(Gtk.Align.CENTER)
        safety.set_halign(Gtk.Align.CENTER)
        safety.append(label(t("Connection permissions"), "headline"))
        self.blocked = label(t("Vehicle access disabled"), "notice")
        safety.append(self.blocked)
        for text in ("This build cannot connect to a vehicle or change any settings.",
                     "A future read-only session requires separate, explicit owner approval.",
                     "Only the simulation below can be approved. Vehicle access stays disabled."):
            safety.append(label(t(text), "support"))
        self.trial = TrialPanel()
        safety.append(self.trial.body)
        back = Gtk.Button(label=t("Back to start"))
        back.connect("clicked", lambda *_: self.navigate("home"))
        safety.append(back)
        self.root.add_named(safety, "safety")
        workspace = box(0)
        self.tabs = Gtk.StackSidebar(stack=self.pages)
        self.tabs.set_size_request(205, -1)
        workspace.append(self.tabs)
        self.pages.set_hexpand(True)
        workspace.append(self.pages)
        self.root.add_named(workspace, "demo")
        self.overview = Overview(self.pages.set_visible_child_name)
        self.pages.add_titled(self.overview.body, "summary", t("Overview"))
        self.faults = FaultsView()
        self.pages.add_titled(self.faults.body, "faults", t("Faults"))
        scroll = Gtk.ScrolledWindow()
        self.pages.add_titled(scroll, "hv", t("HV Battery"))
        for page, (title, _) in CATEGORIES.items():
            self.pages.add_titled(category_page(page), page, t(title))
        self.catalog = CatalogView(history)
        self.pages.add_titled(self.catalog.body, "catalog", t("Catalog"))
        self.timeline = HistoryView()
        self.pages.add_titled(self.timeline.body, "history", t("History"))
        settings = box(16, vertical=True, style="content")
        self.root.add_named(settings, "settings")
        settings.append(label(t("Language"), "headline"))
        self.language = Gtk.DropDown.new_from_strings([t("Automatic"), "EN · English", "TR · Türkçe"])
        self.language.set_selected(i18n.CHOICES.index(i18n.preference(history.directory)))
        self.language.connect("notify::selected", self.change_language)
        settings.append(self.language)
        self.feedback = label(t("Language changes take effect after restart."), "notice")
        settings.append(self.feedback)
        settings.append(label(APP_NAME + "  " + __version__, "metric"))
        settings.append(label(t(DISCLAIMER), "support"))
        body = box(12, vertical=True, style="content")
        scroll.set_child(body)

        top = box()
        self.heading = label(style="headline")
        top.append(self.heading)
        top.append(spacer())
        badge = label(t("DEMO   /   OFFLINE"), "pill")
        badge.add_css_class("observed")
        badge.set_valign(Gtk.Align.CENTER)
        top.append(badge)
        body.append(top)
        self.session = label(t(SOURCE), "support")
        body.append(self.session)
        body.append(label("SoH / SOCE   ·   " + t("Battery health and usable capacity were not measured."), "metric"))

        tools = box(10, style="toolbar-panel")
        self.mode = Gtk.DropDown.new_from_strings([t(s.value) for s in Scenario])
        self.mode.set_tooltip_text(t("Simulator scenario"))
        tools.append(self.mode)
        self.run = Gtk.Button(label=t("Replay and save"))
        self.run.add_css_class("primary")
        self.run.connect("clicked", self.replay)
        tools.append(self.run)
        tools.append(spacer())
        self.records = Gtk.DropDown.new_from_strings([t("History")])
        self.records.set_tooltip_text(t("Open one of the last 50 replays"))
        self.records.connect("notify::selected", self.select)
        tools.append(self.records)
        self.export = Gtk.Button(label=t("Export CSV"))
        self.export.set_tooltip_text(t("Export the displayed replay to the project’s .synthetic directory"))
        self.export.connect("clicked", self.export_csv)
        tools.append(self.export)
        body.append(tools)

        status = box()
        self.origin = label(style="metric")
        self.time = label(style="support")
        status.append(self.origin)
        status.append(spacer())
        status.append(self.time)
        body.append(status)

        grid = Gtk.Grid(column_spacing=12, row_spacing=12, column_homogeneous=True)
        self.tiles = {}
        for i, metric in enumerate(Metric):
            tile = Tile(metric)
            self.tiles[metric] = tile
            grid.attach(tile.body, i % 2, i // 2, 1, 1)
        body.append(grid)
        self.gauge = Gtk.ProgressBar()
        self.gauge.set_tooltip_text(t("State of charge in the demo sample"))
        self.tiles[Metric.SOC].body.append(self.gauge)
        info = box(5, vertical=True, style="info")
        info.append(label(t("Measurement limits"), "metric"))
        for line in (t(UNKNOWN), t(FAULTS)):
            widget = label(line, "support")
            widget.set_wrap(True)
            info.append(widget)
        body.append(info)
        body.append(label(t("Demo PHEV   ·   Lab A   /   2099      •      No vehicle connection"), "support"))
        self.message = label(style="notice")
        self.message.set_selectable(True)
        self.message.set_wrap(True)
        body.append(self.message)
        body.append(label(t(DISCLAIMER), "support"))
        self.navigate("home")

    def navigate(self, page):
        self.root.set_visible_child_name(page)
        self.trial.reset()
        self.home.set_visible(page != "home")
        self.settings.set_visible(page != "settings")

    def open_demo(self, _button):
        self.mode.set_selected(0)
        self.message.set_label("")
        self.pages.set_visible_child_name("summary")
        self.navigate("demo")
        self.preview = capture(Scenario.REPLAY)
        self.origin_text = t("Preview")
        try:
            self.refresh()
        except ERRORS:
            self.saved = []
            self.message.set_label(t("Could not update local history."))
        self.show(self.preview, self.origin_text)

    def change_language(self, dropdown, _spec):
        try:
            i18n.save(self.history.directory, i18n.CHOICES[dropdown.get_selected()])
        except ERRORS:
            self.feedback.set_label(t("Could not save your preference."))
        else:
            self.feedback.set_label(t("Preference saved. Restart BMW Insight to apply."))

    def refresh(self):
        self.saved = self.history.recent()
        self.timeline.refresh(self.saved)
        options = [t("History") + f" ({len(self.saved)})"]
        options.extend(f"{i} · {s.local_time} · {s.count_label}"
                       for i, s in enumerate(self.saved, 1))
        self.records.set_model(Gtk.StringList.new(options))
        self.records.set_selected(0)

    def show(self, snapshot, source):
        self.current = snapshot
        self.overview.update(snapshot)
        self.heading.set_label(t("Synthetic vehicle demo") if snapshot.scenario is Scenario.REPLAY
                               else t("Simulated error"))
        self.catalog.set_snapshot(snapshot)
        self.origin.set_label(f"{source}   /   {snapshot.summary}")
        self.time.set_label(t("Replay   ") + snapshot.local_time)
        for item in snapshot.readings:
            self.tiles[item.metric].update(item)
            if item.metric is Metric.SOC:
                ok = item.state is State.OK
                self.gauge.set_visible(ok)
                self.gauge.set_fraction(float(decode(item.metric, item.data)[0])/100 if ok else 0)

    def select(self, dropdown, _spec):
        index = dropdown.get_selected()
        self.message.set_label("")
        if index == 0:
            self.show(self.preview, self.origin_text)
        elif index <= len(self.saved):
            self.show(self.saved[index-1], t("History"))

    def replay(self, _button):
        self.preview = capture(list(Scenario)[self.mode.get_selected()])
        self.records.set_selected(0)
        self.origin_text = t("Replay")
        self.show(self.preview, self.origin_text)
        try:
            self.history.save(self.preview)
            self.refresh()
        except ERRORS:
            self.message.set_label(t("Could not update local history."))
        else:
            self.message.set_label(t("Demo replay saved to history."))

    def export_csv(self, _button):
        try:
            path = self.history.export(self.current)
        except ERRORS:
            self.message.set_label(t("Could not create CSV file."))
        else:
            self.message.set_label(t("Saved   ·   .synthetic/") + path.name)


def launch(history):
    if GLib.get_application_name() != APP_NAME:
        GLib.set_application_name(APP_NAME)
    display = Gdk.Display.get_default()
    if display is None:
        print(t("No local display. Use --demo for text output."))
        return 1
    provider = Gtk.CssProvider()
    provider.load_from_path(str(Path(__file__).with_name("style.css")))
    dashboard = Dashboard(history)
    Gtk.StyleContext.add_provider_for_display(display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    loop = GLib.MainLoop()
    dashboard.window.connect("close-request", lambda *_: loop.quit())
    dashboard.window.present()
    try:
        loop.run()
    finally:
        dashboard.trial.reset()
        dashboard.window.destroy()
        Gtk.StyleContext.remove_provider_for_display(display, provider)
    return 0
