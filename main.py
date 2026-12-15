# main.py — Phase 2: the real voice copilot.
#
# This is the app. It connects to MSFS, listens on the microphone,
# and runs the fixed commands from tbm850.yaml in the sim — gear,
# flaps, lights, pitot heat. Nothing else. No callouts (Phase 3),
# no checklists (Phase 4).
#
# HOW TO RUN IT (on the sim PC):
#   1. Start MSFS, load a flight in the TBM 850.
#   2. In the voice-copilot folder: python main.py
#   3. Say a command, e.g. "gear up" or "flaps landing".
#      The app sends it to the sim, checks the sim did it, and
#      speaks the read-back.
#   4. Say "copilot stop" to finish. Or press Ctrl+C.
#
# HOW IT FITS TOGETHER
#   mic -> listener.py (Vosk, fixed grammar only) -> a phrase
#   -> commands.py (safety check, send, verify) -> sim.py
#   (SimConnect) -> MSFS -> speaker.py reads the result back.
#
# THE TWO DEC 15 FIXES, KEPT HERE — DO NOT "TIDY" THEM AWAY:
#   1. pyttsx3 only speaks the first line, then goes silent.
#      speaker.py works around it with a fresh engine per line.
#      This file just uses speaker.py as-is.
#   2. The speaker feeds back into the mic: the app hears its own
#      read-back and triggers the command again, forever. So this
#      file PAUSES the listener while speaking, waits until the
#      line is done, sleeps 0.3 seconds, then resumes listening.
#      listener.py also ignores the same phrase repeated within
#      3 seconds, as a second line of defence.

import os
import sys
import time

import yaml

from commands import CommandTable
from listener import Listener
from sim import SimLink
from speaker import Speaker

_HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(_HERE, "tbm850.yaml")


def main():
    with open(PROFILE_PATH, encoding="utf-8") as f:
        profile = yaml.safe_load(f)

    speaker = Speaker()
    table = CommandTable(profile)

    # Connect to the sim first. No point listening if MSFS is not
    # there — the commands would have nowhere to go.
    sim = SimLink()
    if not sim.connect():
        speaker.say("Could not connect to the simulator. "
                    "Is MSFS running with a flight loaded?")
        speaker.wait_until_done()
        speaker.stop()
        return

    try:
        listener = Listener()
    except RuntimeError as e:
        print(e, file=sys.stderr)
        speaker.stop()
        sim.close()
        return

    def speak_result(message):
        """Speak one line, with the listener paused so the mic
        cannot hear its own read-back (Dec 15 feedback fix)."""
        listener.pause()
        speaker.say(message)
        speaker.wait_until_done()
        time.sleep(0.3)
        listener.resume()

    def on_heard(phrase):
        if phrase == "copilot stop":
            speak_result("Copilot stopping.")
            speaker.stop()
            sim.close()
            print("Stopped. Copilot finished.", flush=True)
            os._exit(0)
        # Only ever run phrases from the fixed command table.
        ok, message = table.run(phrase, sim)
        print(f"Heard {phrase!r} -> {message}", flush=True)
        speak_result(message)

    speaker.say("Copilot ready. Say a command.")
    speaker.wait_until_done()
    print("Copilot ready. Say a command, or 'copilot stop' to stop.",
          flush=True)
    try:
        listener.start(on_heard)
    finally:
        speaker.stop()
        sim.close()
        print("Copilot finished.", flush=True)


if __name__ == "__main__":
    main()
