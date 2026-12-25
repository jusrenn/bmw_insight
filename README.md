# BMW Insight

An independent, offline Python and GTK 4 diagnostic simulator. This project is not affiliated with BMW.
**Every vehicle value, profile and scenario in this build is synthetic.** There is no network transport, vehicle access, fault clearing, coding or actuation.

## Run from source

Use Python 3.10+ on Debian. The GUI needs PyGObject and GTK 4. The CLI uses only the standard library.

~~~sh
python3 -m bmw_insight
python3 -m bmw_insight --demo
python3 -m bmw_insight --history
python3 -m bmw_insight --export
~~~

Choose **Demo Mode** to browse an illustrative dashboard. The sidebar groups faults, batteries, powertrain, safety, service and equipment. Four synthetic battery values exercise the display. Other fields show missing data, simulated rejection or unverified support. A rejected request is never a fault count. No health or capacity estimate is inferred from charge level.

**Connect to Vehicle** opens an offline rehearsal. Select simulated Ethernet, approve a single simulation and run it. The rehearsal uses only memory, validates the simulated route and gateway, checks four fixed reads and closes. It cannot connect to hardware. Recorded choices, SQLite history and CSV exports stay in the ignored local .synthetic directory. Simulation consent is never saved. Settings can select English or Turkish at the next launch.

## Türkçe

Tüm araç bilgileri sentetiktir. Gerçek araç bağlantısı yoktur. Demo Modu ile örnek ekranları inceleyebilirsiniz. Araca Bağlan yalnızca bellek içi provayı açar. Ayarlar bölümünde seçilen dil yeniden başlatıldığında uygulanır. Doluluk verisinden sağlık oranı hesaplanmaz.

## Tests

Run from the project root. The second command includes the local GTK tests on a Wayland desktop.

~~~sh
python3 -B -m unittest discover -v
GDK_BACKEND=wayland GTK_A11Y=none GSK_RENDERER=cairo GSETTINGS_BACKEND=memory BMW_INSIGHT_GUI_TEST=1 G_DEBUG=fatal-warnings python3 -B -m unittest discover -v
~~~

The research schemas in candidates.py are isolated experiments on made-up inbound byte strings. They do not authorize any extra requests or display readings. See [third-party notices](THIRD-PARTY-NOTICES.md). No project-wide license has been selected.

The simulation guards each response fragment and rejects conflicting gateways. Offline status-bit tests cover all 256 masks. No manufacturer fault descriptions are included.

An unsupported diagnostic status bit yields an unknown count. Only supported bits can produce a zero count. Long labels wrap on smaller displays.
