# test_callouts.py — Phase 3 test, typed and offline.
#
# No mic, no MSFS. It feeds the watcher a scripted flight —
# a takeoff roll, liftoff, a climb, then an approach — and prints
# the callouts it would speak, in order. Run it in the
# voice-copilot folder:
#   python test_callouts.py
#
# What it should print, in this order:
#   airspeed alive, rotate, V2, positive rate, gear up?,
#   1000 to go to 5000 feet, 1000 to go, sink rate, 500,
#   minimums, 100, Nice landing Captain
# (the sink-rate case is on the way down, at 900 ft with
# -1200 fpm, just after "1000 to go" and before the 500
# callout; the landing verdict comes from the -200 fpm
# vertical speed just before touchdown).
#
# It also checks the things that must NOT happen:
#   - no landing callout while climbing out through 500 ft;
#   - no takeoff callout repeated in the same takeoff;
#   - "sink rate" at most once in 10 seconds.

import sys

from callouts import CalloutWatcher

# Fake states: airspeed in kt, height in ft AGL, vertical speed
# in fpm, on the ground or not, indicated altitude in ft, and
# the autopilot's selected altitude in ft (0 = none set).
# Times are in seconds, and the clock only moves forward when
# the script says so.
TAKEOFF = [
    # Parked, then rolling.
    (0, 0, 0, True, 0, 0, 0),
    (20, 0, 0, True, 1, 0, 0),
    (40, 0, 0, True, 2, 0, 0),      # airspeed alive
    (60, 0, 0, True, 3, 0, 0),
    (85, 0, 0, True, 4, 0, 0),      # rotate
    (100, 0, 0, True, 5, 0, 0),
    (110, 0, 0, True, 6, 0, 0),     # V2
    # Liftoff: airborne, climbing.
    (115, 50, 500, False, 7, 100, 0),  # positive rate, gear up?
    (120, 300, 800, False, 8, 400, 0),
    (130, 600, 900, False, 9, 700, 0),  # climbing through 500: silent
    (140, 1600, 1000, False, 10, 1700, 0),
    (150, 3000, 500, False, 11, 3100, 0),
]

APPROACH = [
    # Descending from cruise to 5000 ft (autopilot target).
    (130, 2000, -600, False, 12, 6500, 5000),
    (120, 1500, -600, False, 13, 5900, 5000),  # 1000 to go to 5000
    (110, 1200, -600, False, 14, 5200, 5000),
    (100, 1000, -600, False, 15, 1100, 0),  # 1000 to go (AGL)
    (100, 900, -1200, False, 16, 1000, 0),  # sink rate (below 1000 ft)
    (100, 850, -1200, False, 17, 950, 0),  # still sinking: no repeat
    (95, 700, -600, False, 18, 800, 0),
    (90, 500, -500, False, 19, 600, 0),    # 500
    (85, 300, -500, False, 20, 400, 0),
    (80, 200, -400, False, 21, 300, 0),    # minimums
    (75, 150, -400, False, 22, 250, 0),
    (70, 100, -300, False, 23, 200, 0),    # 100
    (60, 20, -200, False, 24, 120, 0),
    (50, 0, 0, True, 25, 100, 0),          # touchdown: -200 fpm
]

EXPECTED = ["airspeed alive", "rotate", "V2", "positive rate",
            "gear up?", "1000 to go to 5000 feet", "1000 to go",
            "sink rate", "500", "minimums", "100",
            "Nice landing Captain"]


def main():
    spoken = []

    def fake_speak(text):
        spoken.append(text)
        print(f"  -> {text}", flush=True)

    watcher = CalloutWatcher(speak=fake_speak)
    print("Takeoff:", flush=True)
    for airspeed, alt, vs, on_ground, now, ind_alt, target_alt in TAKEOFF:
        watcher.update({"airspeed": airspeed, "alt_agl": alt,
                        "vertical_speed": vs, "on_ground": on_ground,
                        "indicated_altitude": ind_alt,
                        "autopilot_altitude": target_alt},
                       now=float(now))
        watcher._speak_pending()
    print("Approach:", flush=True)
    for airspeed, alt, vs, on_ground, now, ind_alt, target_alt in APPROACH:
        watcher.update({"airspeed": airspeed, "alt_agl": alt,
                        "vertical_speed": vs, "on_ground": on_ground,
                        "indicated_altitude": ind_alt,
                        "autopilot_altitude": target_alt},
                       now=float(now))
        watcher._speak_pending()

    print(f"\nSpoken, in order: {spoken}", flush=True)
    if spoken == EXPECTED:
        print("PASS — callouts in the right order, nothing extra.",
              flush=True)
        return 0
    print(f"FAIL — expected: {EXPECTED}", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
