# spike.py — Phase 0 spike for the voice copilot.
#
# A "spike" is a small throwaway experiment: prove one thing works before
# building the real app. Here the one thing is: can Python talk to MSFS
# on the sim PC through SimConnect, and read the gear and flap state?
#
# HOW TO RUN IT (on the sim PC only, Dec 7 session):
#   1. Start MSFS, load a flight in the TBM 850.
#   2. pip install -r requirements.txt   (once, first time only)
#   3. python spike.py
#   4. Move the gear and flap levers in the sim — the script speaks
#      each change out loud. Press Ctrl+C to stop.
#
# If it speaks the aircraft name and the gear/flap changes, Phase 0
# passes and we build the real app on top of this. If it cannot connect,
# we have learned that cheaply, before writing any real code.
#
# The variable names used below (GEAR_TOTAL_PCT_EXTENDED, and so on)
# come from the Python-SimConnect library itself, checked Nov 30, 2026.

import time

import pyttsx3
from SimConnect import AircraftRequests, SimConnect


def say(engine, text):
    """Speak one line out loud, and print it too (so you can see it)."""
    print(text)
    engine.say(text)
    engine.runAndWait()


def describe_gear(percent_extended):
    """Turn the gear percentage into plain words.

    GEAR_TOTAL_PCT_EXTENDED is 0 when the gear is fully up,
    100 when it is fully down, and in between while it is moving.
    """
    if percent_extended is None:
        return "gear unknown"
    if percent_extended >= 99:
        return "gear down"
    if percent_extended <= 1:
        return "gear up"
    return "gear moving"


def main():
    # The speech engine. On Windows this uses the built-in Windows
    # voices — nothing to download, nothing online.
    engine = pyttsx3.init()

    # Connect to the sim. This only works while MSFS is running with a
    # flight loaded, on this same PC. If it fails, the message below
    # tells you so instead of crashing with a wall of errors.
    try:
        sm = SimConnect()
    except Exception:
        say(engine, "Could not connect to the simulator. "
                    "Is MSFS running with a flight loaded?")
        return

    # AircraftRequests is the helper that reads values from the sim.
    # _time=2000 means each value is refreshed at most every 2 seconds.
    aq = AircraftRequests(sm, _time=2000)

    # TITLE is the exact aircraft name MSFS uses for the loaded plane.
    # Printing it answers one of the Phase 0 open items: the exact
    # MSFS title string for the TBM 850, which the app needs later.
    title = aq.get("TITLE")
    say(engine, f"Connected. Aircraft is {title}.")

    # Remember the last gear/flap state, so we only speak when
    # something actually changes — otherwise it would talk non-stop.
    last_gear = None
    last_flaps = None

    try:
        while True:
            # Read the three things the spike cares about.
            gear_pct = aq.get("GEAR_TOTAL_PCT_EXTENDED")
            flaps = aq.get("FLAPS_HANDLE_INDEX")
            airspeed = aq.get("AIRSPEED_INDICATED")

            gear_text = describe_gear(gear_pct)

            # Speak only on a change.
            if gear_text != last_gear:
                say(engine, gear_text)
                last_gear = gear_text
            if flaps != last_flaps:
                # Flap index: 0 is up, 1 is takeoff, 2 is landing
                # (to be confirmed in the sim — see tbm850.yaml).
                say(engine, f"Flaps position {flaps}")
                last_flaps = flaps

            # Airspeed is printed every loop so you can watch it,
            # but not spoken — it changes constantly and would talk
            # over everything. It is here to prove the sim link
            # carries live numbers, not just switch positions.
            if airspeed is not None:
                print(f"Airspeed: {airspeed:.0f} knots")

            time.sleep(2)
    except KeyboardInterrupt:
        # Ctrl+C stops the loop cleanly.
        say(engine, "Spike finished.")
    finally:
        # Always close the SimConnect link, even if something went wrong.
        sm.exit()


if __name__ == "__main__":
    main()
