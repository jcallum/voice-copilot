# test_checklist.py — Phase 4 test: checklists, typed not spoken.
#
# This proves the checklist runner works, WITHOUT the microphone.
# You pick a checklist by number, it prints (and speaks) each
# item, and you type checked / repeat / skip / stop. No sim
# needed — checklists never touch MSFS.
#
# HOW TO RUN IT (on the sim PC):
#   1. In the voice-copilot folder: python test_checklist.py
#   2. Type the number of a checklist, e.g. 3 for Before Takeoff.
#   3. It speaks each item, e.g. "Flight controls, check".
#      Type one of these and press Enter:
#        checked   (also: check, next) — item done, next one
#        repeat    — hear the item again
#        skip      — move on without confirming
#        stop      — end this checklist early
#   4. When a checklist finishes it says "Checklist complete"
#      and shows the list again. Type stop at the list to finish.
#
# If it speaks every item and "checked" moves it on, the typed
# test passes — then try the voice version, main_checklist.py.

import os
import sys

from checklist import load_checklists

try:
    from speaker import Speaker
except ImportError as e:
    # A missing library should print a plain instruction, not a
    # wall of traceback — John runs this on the sim PC.
    print(f"Missing library: {e}", file=sys.stderr)
    print("Run: pip install -r requirements.txt", file=sys.stderr)
    sys.exit(1)

_HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    checklists = load_checklists()
    keys = list(checklists.keys())
    speaker = Speaker()

    print("Checklist test. No mic needed, no sim needed.", flush=True)
    print("Type a number to pick a checklist, or 'stop' to finish.",
          flush=True)

    try:
        while True:
            print(flush=True)
            for i, key in enumerate(keys, start=1):
                checklist = checklists[key]
                print(f"  {i}. {checklist.name} "
                      f"({len(checklist)} items)", flush=True)
            try:
                choice = input("> ").strip().lower()
            except EOFError:
                break
            if choice in ("stop", "quit", "exit", "copilot stop"):
                break
            if not choice.isdigit() or not 1 <= int(choice) <= len(keys):
                print("Type a number from the list, or 'stop'.", flush=True)
                continue
            checklist = checklists[keys[int(choice) - 1]]

            def say(text):
                speaker.say(text)
                speaker.wait_until_done()

            def wait_response():
                try:
                    return input("(checked / repeat / skip / stop) > ")
                except EOFError:
                    return "stop"

            checklist.run(say, wait_response)
    except KeyboardInterrupt:
        pass
    finally:
        speaker.stop()
        print("Checklist test finished.", flush=True)


if __name__ == "__main__":
    main()
