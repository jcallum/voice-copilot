# test_vs_agl_fallback.py — Dec 21, 2026 (TBM Test 4 fix test).
#
# Typed and offline, like test_vs_fallback.py. Feeds the watcher a
# scripted takeoff and landing with BOTH vertical_speed and
# indicated_altitude set to None throughout — the way the live sim
# behaved on the Dec 21 flight, where test_vs_fallback.py passes
# offline but no vertical-speed callout fired in the air.
#
# The watcher must still fire "positive rate", "sink rate" and the
# landing verdict, this time estimating vertical speed from the
# height above ground changing between polls. Height above ground
# is proven to come back in flight (the 1000 / 500 / minimums /
# 100 callouts all fire from it).
#
# The "1000 to go to [target]" callout cannot fire here: with no
# indicated altitude there is no MSL altitude to compare against
# the autopilot target, so it is not in the expected list.
#
# Run it in the voice-copilot folder:
#   python test_vs_agl_fallback.py
#
# It should print PASS. test_callouts.py (with a real vertical
# speed) and test_vs_fallback.py (indicated altitude present)
# must still pass too.

import sys

from callouts import CalloutWatcher

# (airspeed, alt_agl, vs, on_ground, now, indicated_alt, target)
TAKEOFF = [
    (0, 0, None, True, 0, None, 0),
    (40, 0, None, True, 1, None, 0),       # airspeed alive
    (85, 0, None, True, 2, None, 0),       # rotate
    (110, 0, None, True, 3, None, 0),      # V2
    (115, 50, None, False, 4, None, 0),    # liftoff
    (120, 300, None, False, 5, None, 0),   # positive rate, gear up?
    (130, 600, None, False, 6, None, 0),
]

APPROACH = [
    (130, 2000, None, False, 12, None, 0),
    (120, 1500, None, False, 13, None, 0),
    (110, 1200, None, False, 14, None, 0),
    (100, 1010, None, False, 15, None, 0),
    (100, 990, None, False, 16, None, 0),  # 1000 to go + sink rate
    (100, 970, None, False, 17, None, 0),
    (90, 500, None, False, 18, None, 0),   # 500
    (80, 200, None, False, 19, None, 0),   # minimums
    (70, 100, None, False, 20, None, 0),   # 100
    (60, 97, None, False, 21, None, 0),    # final: -3 ft in 1 s
    (50, 0, None, True, 22, None, 0),      # touchdown: -180 fpm
]

EXPECTED = ["airspeed alive", "rotate", "V2", "positive rate",
            "gear up?", "1000 to go", "sink rate", "500",
            "minimums", "100", "Nice landing Captain"]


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
        print("PASS — callouts fire with vertical speed and "
              "indicated altitude both missing.", flush=True)
        return 0
    print(f"FAIL — expected: {EXPECTED}", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
