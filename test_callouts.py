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
#   1000 to go, sink rate, 500, minimums, 100
# (the sink-rate case is on the way down, at 900 ft with
# -1200 fpm, just after "1000 to go" and before the 500
# callout).
#
# It also checks the things that must NOT happen:
#   - no landing callout while climbing out through 500 ft;
#   - no takeoff callout repeated in the same takeoff;
#   - "sink rate" at most once in 10 seconds.

import sys

from callouts import CalloutWatcher

# Fake states: airspeed in kt, height in ft AGL, vertical speed
# in fpm, on the ground or not. Times are in seconds, and the
# clock only moves forward when the script says so.
TAKEOFF = [
    # Parked, then rolling.
    (0, 0, 0, True, 0),
    (20, 0, 0, True, 1),
    (40, 0, 0, True, 2),      # airspeed alive
    (60, 0, 0, True, 3),
    (85, 0, 0, True, 4),      # rotate
    (100, 0, 0, True, 5),
    (110, 0, 0, True, 6),     # V2
    # Liftoff: airborne, climbing.
    (115, 50, 500, False, 7),  # positive rate, then gear up?
    (120, 300, 800, False, 8),
    (130, 600, 900, False, 9),  # climbing through 500 ft: silent
    (140, 1600, 1000, False, 10),
    (150, 3000, 500, False, 11),
]

APPROACH = [
    # Descending from cruise.
    (130, 2000, -600, False, 12),
    (120, 1500, -600, False, 13),
    (110, 1200, -600, False, 14),
    (100, 1000, -600, False, 15),  # 1000 to go
    (100, 900, -1200, False, 16),  # sink rate (below 1000 ft)
    (100, 850, -1200, False, 17),  # still sinking: no repeat yet
    (95, 700, -600, False, 18),
    (90, 500, -500, False, 19),    # 500
    (85, 300, -500, False, 20),
    (80, 200, -400, False, 21),    # minimums
    (75, 150, -400, False, 22),
    (70, 100, -300, False, 23),    # 100
    (60, 20, -200, False, 24),
    (50, 0, 0, True, 25),          # touchdown
]

EXPECTED = ["airspeed alive", "rotate", "V2", "positive rate",
            "gear up?", "1000 to go", "sink rate", "500",
            "minimums", "100"]


def main():
    spoken = []

    def fake_speak(text):
        spoken.append(text)
        print(f"  -> {text}", flush=True)

    watcher = CalloutWatcher(speak=fake_speak)
    print("Takeoff:", flush=True)
    for airspeed, alt, vs, on_ground, now in TAKEOFF:
        watcher.update({"airspeed": airspeed, "alt_agl": alt,
                        "vertical_speed": vs, "on_ground": on_ground},
                       now=float(now))
        watcher._speak_pending()
    print("Approach:", flush=True)
    for airspeed, alt, vs, on_ground, now in APPROACH:
        watcher.update({"airspeed": airspeed, "alt_agl": alt,
                        "vertical_speed": vs, "on_ground": on_ground},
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
