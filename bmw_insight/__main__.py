from contextlib import closing
import sys

from . import APP_NAME, DISCLAIMER, __version__, i18n
from .i18n import t
from .presentation import BANNER, describe
from .simulator import Scenario
from .snapshot import capture
from .storage import ERRORS, LOCAL, History


def main(argv=None, *, directory=LOCAL):
    i18n.configure(directory)
    args = sys.argv[1:] if argv is None else argv
    options = {
        "--demo": "Show and save a replay",
        "--history": "Show the last 50 replays",
        "--export": "Export the latest replay to CSV",
        "--version": "Show version",
        "--help": "Show this help",
    }
    if len(args) > 1 or (args and args[0] not in options and args[0] != "-h"):
        print(t("Invalid option. Use --help for available options."), file=sys.stderr)
        raise SystemExit(2)
    action = args[0] if args else None
    if action in ("--help", "-h"):
        print(APP_NAME + t(BANNER), t(DISCLAIMER), sep="\n")
        print(t("Usage"), "  python3 -m bmw_insight")
        for flag, text in options.items():
            print(f"  {flag:12} {t(text)}")
        return 0
    if action == "--version":
        print(APP_NAME, __version__)
        return 0
    try:
        with closing(History(directory)) as history:
            if action == "--demo":
                snapshot = capture(Scenario.REPLAY)
                history.save(snapshot)
                print(describe(snapshot))
                return 0
            if action:
                records = history.recent()
                if not records:
                    print(t("DEMO · No saved records."))
                    return 1 if action == "--export" else 0
                if action == "--export":
                    print("DEMO ·", history.export(records[0]))
                else:
                    print("\n\n".join(map(describe, records)))
                return 0
            from .gui import launch
            return launch(history)
    except ERRORS:
        print(t("Could not read or save local demo data."), file=sys.stderr)
        return 1
    except ImportError:
        print(t("GTK 4 and PyGObject are required. Use --demo for text output."), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
