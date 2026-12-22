# test_vs_fallback.py — Dec 20, 2026 (TBM Test 3 fix test).
#
# Typed and offline, like test_callouts.py. Feeds the watcher a
# scripted takeoff and landing with vertical_speed set to None
# throughout — the way the live sim behaved on Dec 20 — and
# checks the callouts still fire, using the vertical speed
# estimated from the indicated altitude changing between polls.
#
# Run it in the voice-copilot folder:
#   python test_vs_fallback.py
#
# It should print PASS. test_callouts.py (with a real vertical
# speed) must still pass too.

import sys

from callouts import CalloutWatcher

# (airspeed, alt_agl, vs, on_ground, now, indicated_alt, target)
TAKEOFF = [
    (0, 0, None, True, 0, 0, 0),
    (40, 0, None, True, 1, 0, 0),       # airspeed alive
    (85, 0, None, True, 2, 0, 0),       # rotate
    (110, 0, None, True, 3, 0, 0),      # V2
    (115, 50, None, False, 4, 100, 0),  # liftoff
    (120, 300, None, False, 5, 400, 0),  # positive rate, gear up?
    (130, 600, None, False, 6, 700, 0),
]

APPROACH = [
    (130, 2000, None, False, 12, 6500, 5000),
    (120, 1500, None, False, 13, 5900, 5000),  # 1000 to go to 5000
    (110, 1200, None, False, 14, 5200, 5000),
    (100, 1000, None, False, 15, 1100, 0),     # 1000 to go (AGL)
    (100, 900, None, False, 16, 1000, 0),
    (90, 500, None, False, 17, 600, 0),        # 500
    (80, 200, None, False, 18, 300, 0),        # minimums
    (70, 100, None, False, 19, 200, 0),        # 100
    (60, 20, None, False, 20, 197, 0),  # final: -3 ft in 1 s
    (50, 0, None, True, 21, 194, 0),           # touchdown: -180 fpm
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
    for airspeed, alt, vs, on_ground, now, ind_alt, target in (
            TAKEOFF + APPROACH):
        watcher.update({"airspeed": airspeed, "alt_agl": alt,
                        "vertical_speed": vs, "on_ground": on_ground,
                        "indicated_altitude": ind_alt,
                        "autopilot_altitude": target},
                       now=float(now))
        watcher._speak_pending()

    print(f"\nSpoken, in order: {spoken}", flush=True)
    if spoken == EXPECTED:
        print("PASS — callouts fire with vertical speed missing.",
              flush=True)
        return 0
    print(f"FAIL — expected: {EXPECTED}", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
