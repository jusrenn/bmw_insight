"""Explicit, ephemeral consent for a simulation only."""
from gi.repository import Gtk

from .i18n import t
from .preflight import Adapter, Blocked
from .session import Trial
from .simulator import Scenario
from .widgets import box, label


class TrialPanel:
    def __init__(self):
        self.pending = None
        self.body = box(12, vertical=True, style="tile")
        self.body.append(label(t("Connection rehearsal · simulation only"), "metric"))
        self.body.append(label(t("Virtual interfaces only. No IP or route settings are changed."), "support"))
        controls = box(style="toolbar-panel")
        self.adapter = Gtk.DropDown.new_from_strings([t("Select interface"), *(t(a.value) for a in Adapter)])
        self.scenario = Gtk.DropDown.new_from_strings([t(s.value) for s in Scenario])
        controls.append(self.adapter)
        controls.append(self.scenario)
        self.body.append(controls)
        self.result = label(style="notice")
        self.result.set_wrap(True)
        self.body.append(self.result)
        self.approval = Gtk.CheckButton(label=t("I approve one simulated session with four read-only requests."))
        self.body.append(self.approval)
        self.run = Gtk.Button(label=t("Run simulation"))
        self.body.append(self.run)
        self.adapter.connect("notify::selected", self.prepare)
        self.scenario.connect("notify::selected", self.prepare)
        self.approval.connect("toggled", self.toggle)
        self.run.connect("clicked", self.execute)
        self.reset()

    def reset(self):
        self.adapter.set_selected(0)
        self.scenario.set_selected(0)
        self.prepare()

    def prepare(self, *_):
        if self.pending:
            self.pending.cancel()
        self.pending = None
        self.approval.set_active(False)
        selected = self.adapter.get_selected()
        if selected == 0:
            self.result.set_label(t("Choose a simulated interface to check."))
        else:
            try:
                self.pending = Trial(list(Adapter)[selected-1], list(Scenario)[self.scenario.get_selected()])
            except Blocked as error:
                self.result.set_label(str(error))
            else:
                self.result.set_label(t("Ethernet ready. The simulated default route stays on Wi-Fi."))
        self.approval.set_sensitive(self.pending is not None)
        self.toggle()

    def toggle(self, *_):
        self.run.set_sensitive(self.pending is not None and self.approval.get_active())

    def execute(self, _button):
        if self.pending is None or not self.approval.get_active():
            return
        trial, self.pending = self.pending, None
        self.approval.set_active(False)
        self.approval.set_sensitive(False)
        try:
            trial.run(approved=True)
        except TimeoutError:
            message = "Simulation stopped · timeout."
        except ConnectionError:
            message = "Simulation stopped · disconnected."
        except ValueError:
            message = "Simulation stopped · response, route or endpoint rejected."
        else:
            message = "Simulation complete · one gateway, four readings, session closed."
        self.prepare()
        self.result.set_label(t(message))
