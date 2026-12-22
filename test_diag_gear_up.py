# test_diag_gear_up.py — Dec 22, 2026 (gear-up diagnostic).
#
# Typed and offline. Runs "gear up" through CommandTable with a
# fake sim, and checks the diagnostic line it prints just after
# the gear is raised shows the vertical speed the sim actually
# returned — None, 0, or a real positive number — alongside
# indicated altitude and height above ground. Those three values
# are what separate the three possible faults in flight.
#
# Run it in the voice-copilot folder:
#   python test_diag_gear_up.py
# It should print PASS.

import io
import os
import sys
from contextlib import redirect_stdout

import yaml

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

from commands import CommandTable


class FakeSim:
    """A sim that is airborne, gear down, then gear up on command."""

    def __init__(self, vertical_speed, indicated_altitude, alt_agl):
        self._state = {
            "airspeed": 120,
            "on_ground": False,
            "vertical_speed": vertical_speed,
            "indicated_altitude": indicated_altitude,
            "alt_agl": alt_agl,
        }
        self._gear_calls = 0

    def state(self):
        return dict(self._state)

    def get(self, name):
        if name == "GEAR_TOTAL_PCT_EXTENDED":
            return 1.0
        return None

    def gear_is_up(self):
        # First call (the "already there" check): gear still down.
        # Later calls (verification): gear is up.
        self._gear_calls += 1
        return self._gear_calls > 1

    def gear_is_down(self):
        return False

    def send_event(self, event, value=0):
        return True

    def wait_for(self, check, timeout=5.0, interval=0.5):
        for _ in range(10):
            if check():
                return True
        return False


def run_case(vertical_speed, indicated_altitude, alt_agl, expected):
    with open(os.path.join(_HERE, "tbm850.yaml"), encoding="utf-8") as f:
        profile = yaml.safe_load(f)
    table = CommandTable(profile)
    sim = FakeSim(vertical_speed, indicated_altitude, alt_agl)
    buf = io.StringIO()
    with redirect_stdout(buf):
        ok, message = table.run("gear up", sim)
    assert ok, f"gear up failed: {message!r}"
    assert message == "Gear up", f"message {message!r}"
    assert expected in buf.getvalue(), (
        f"diagnostic line missing {expected!r} in:\n{buf.getvalue()}")


def main():
    # None: the sim never returns vertical speed.
    run_case(None, None, 300,
             "vertical_speed=None fpm, indicated_altitude=None ft, "
             "height_above_ground=300 ft")
    # 0: it returns it, stuck at zero in a climb.
    run_case(0, 1500, 300,
             "vertical_speed=0 fpm, indicated_altitude=1500 ft, "
             "height_above_ground=300 ft")
    # A real climb rate.
    run_case(850, 1500, 300,
             "vertical_speed=850 fpm, indicated_altitude=1500 ft, "
             "height_above_ground=300 ft")
    print("PASS — gear-up diagnostic prints vertical speed, "
          "indicated altitude and height above ground.")


if __name__ == "__main__":
    main()
