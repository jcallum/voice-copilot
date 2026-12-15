# test_phase2.py — Phase 2 test: the command path, typed not spoken.
#
# This proves the sim link and the safety checks work, WITHOUT
# the microphone. You type a command phrase, it runs exactly the
# same code main.py uses, and it prints (and speaks) the result.
# Use it to check the commands work before trusting the mic with
# them — especially "gear up", which you do NOT want to test for
# the first time by voice in the air.
#
# HOW TO RUN IT (on the sim PC):
#   1. Start MSFS, load a flight in the TBM 850.
#   2. In the voice-copilot folder: python test_phase2.py
#   3. It prints the current state (gear, flaps, speed, lights).
#   4. Type a command, e.g. flaps takeoff, and press Enter.
#      It sends it to the sim, checks the sim did it, and prints
#      and speaks the result.
#   5. Type stop (or press Ctrl+C) to finish.
#
# GOOD FIRST TESTS, ON THE GROUND, PARKED:
#   - flaps takeoff     (flaps should move to the middle detent)
#   - flaps landing     (full flap — refused above 122 kts, so
#                        try it parked, or slow, to see it work)
#   - landing lights on (lights should come on)
#   - gear up           (REFUSED on the ground — that is the
#                        safety check working, not a failure)
#   - gear down         (already down on the ground — it says so)
# In the air, "gear up" should work once you are off the ground
# and below the gear retraction limit.

import os
import sys

import yaml

from commands import CommandTable
from sim import SimLink
from speaker import Speaker

_HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(_HERE, "tbm850.yaml")


def print_state(sim):
    """Print the current sim state, one line per thing."""
    state = sim.state()
    print("Current state:", flush=True)
    print(f"  Aircraft: {state.get('title')}", flush=True)
    print(f"  Gear: {state.get('gear_pct')}% extended", flush=True)
    print(f"  Flaps handle: {state.get('flaps_index')}", flush=True)
    print(f"  Airspeed: {state.get('airspeed')} knots", flush=True)
    print(f"  Height above ground: {state.get('alt_agl')} feet", flush=True)
    print(f"  On ground: {state.get('on_ground')}", flush=True)
    print(f"  Landing lights: {state.get('light_landing')}", flush=True)
    print(f"  Taxi lights: {state.get('light_taxi')}", flush=True)
    print(f"  Strobes: {state.get('light_strobe')}", flush=True)
    print(f"  Nav lights: {state.get('light_nav')}", flush=True)
    print(f"  Pitot heat: {state.get('pitot_heat')}", flush=True)


def main():
    with open(PROFILE_PATH, encoding="utf-8") as f:
        profile = yaml.safe_load(f)

    table = CommandTable(profile)
    speaker = Speaker()

    sim = SimLink()
    if not sim.connect():
        print("Could not connect. Is MSFS running with a flight loaded?",
              flush=True)
        speaker.stop()
        return

    print("Phase 2 test. Type a command phrase, or 'stop' to finish.",
          flush=True)
    print("Commands: " + ", ".join(table.phrases()), flush=True)
    print_state(sim)

    try:
        while True:
            try:
                phrase = input("> ").strip().lower()
            except EOFError:
                break
            if phrase in ("stop", "quit", "exit", "copilot stop"):
                break
            if not phrase:
                continue
            ok, message = table.run(phrase, sim)
            print(f"  -> {message}", flush=True)
            speaker.say(message)
            speaker.wait_until_done()
            print_state(sim)
    except KeyboardInterrupt:
        pass
    finally:
        speaker.stop()
        sim.close()
        print("Phase 2 test finished.", flush=True)


if __name__ == "__main__":
    main()
