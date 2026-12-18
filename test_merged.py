# test_merged.py — merged app test: commands + checklists, typed.
#
# This proves the merged main.py logic works, WITHOUT the
# microphone and WITHOUT the simulator. It exercises both paths
# through the same code main.py uses:
#   - a sim command, typed: with no sim it must say plainly
#     "Simulator is not connected" and do nothing in the sim;
#   - a checklist, typed: pick it by name, answer its items.
#
# HOW TO RUN IT (on the sim PC, no MSFS needed):
#   1. In the voice-copilot folder: python test_merged.py
#   2. Type a sim command, e.g. gear up — it says
#      "Simulator is not connected." (That is the test passing:
#      it did not crash, and it did not pretend to run it.)
#   3. Type a checklist name, e.g. checklist before takeoff.
#      It speaks each item — challenge only, e.g. "Flaps" —
#      and you type the response, e.g. set / auto / on, or
#      checked, repeat, skip, or stop checklist.
#   4. Type copilot stop (or stop) to finish.
#
# If both paths work typed, the merged app is ready for the
# voice version, main.py. To test commands for real, run
# test_phase2.py with MSFS running instead.

import os
import sys

import yaml

from checklist import load_checklists, start_phrases
from commands import CommandTable

try:
    from speaker import Speaker
except ImportError:
    Speaker = None

try:
    from sim import SimLink
except ImportError:
    # SimConnect is not installed on this machine. That is fine
    # for this test — commands just report no simulator.
    SimLink = None

_HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(_HERE, "tbm850.yaml")


def main():
    with open(PROFILE_PATH, encoding="utf-8") as f:
        profile = yaml.safe_load(f)
    checklists = load_checklists(PROFILE_PATH)
    table = CommandTable(profile)

    start_map = {}  # phrase -> checklist key
    for key in checklists:
        for phrase in start_phrases(key):
            start_map[phrase] = key

    speaker = None
    if Speaker is not None:
        try:
            speaker = Speaker()
        except Exception:
            speaker = None

    def say(text):
        print(f"Copilot: {text}", flush=True)
        if speaker is not None:
            speaker.say(text)
            speaker.wait_until_done()

    # Try the sim, but do not exit if MSFS is not running —
    # that is the point of this test.
    sim = None
    sim_connected = False
    if SimLink is not None:
        try:
            sim = SimLink()
            sim_connected = sim.connect()
        except Exception as e:
            print(f"(Sim connection failed: {e})", flush=True)
            sim = None
    if sim_connected:
        print("Simulator connected.", flush=True)
    else:
        print("No simulator connection — commands will say so, "
              "checklists still work.", flush=True)

    print("Merged test. No mic needed, no sim needed.", flush=True)
    print("Type a command (e.g. gear up), a checklist name "
          "(e.g. checklist before takeoff), or 'copilot stop'.",
          flush=True)
    print("Checklists: " + ", ".join(
        c.name for c in checklists.values()), flush=True)

    stop_flag = {"stop": False}

    def wait_response():
        try:
            reply = input("(response / checked / repeat / skip / "
                          "stop checklist) > ").strip().lower()
        except EOFError:
            return "stop checklist"
        if reply in ("copilot stop", "stop"):
            stop_flag["stop"] = True
            return "copilot stop"
        return reply

    try:
        while not stop_flag["stop"]:
            try:
                phrase = input("> ").strip().lower()
            except EOFError:
                break
            if not phrase:
                continue
            if phrase in ("stop", "quit", "exit", "copilot stop"):
                break
            if phrase in start_map:
                checklist = checklists[start_map[phrase]]
                result = checklist.run(say, wait_response)
                print(f"Checklist {result}.", flush=True)
                if stop_flag["stop"]:
                    break
                continue
            if phrase in table.phrases():
                if not sim_connected:
                    say("Simulator is not connected.")
                    print("  (No sim: command not run.)", flush=True)
                else:
                    ok, message = table.run(phrase, sim)
                    say(message)
                continue
            print(f"Ignored: {phrase!r} — say a command, e.g. "
                  f"'gear up', or a checklist name, e.g. "
                  f"'checklist before takeoff'.", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        if speaker is not None:
            speaker.stop()
        if sim is not None:
            sim.close()
        print("Merged test finished.", flush=True)


if __name__ == "__main__":
    main()
