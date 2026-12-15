# test_phase1.py — Phase 1 test: voice in, voice out.
#
# This proves the two new parts work together, with NO sim involved:
#   you speak a command -> the listener hears it -> the speaker
#   reads it back out loud. Nothing is sent to MSFS yet — that is
#   Phase 2. If this test passes, Phase 1 is done.
#
# HOW TO RUN IT (on the sim PC):
#   1. pip install -r requirements.txt   (once — adds sounddevice)
#   2. Download the Vosk small English model and unzip it in this
#      folder, so there is a folder called
#      vosk-model-small-en-us-0.15 next to this file. See listener.py.
#   3. python test_phase1.py
#   4. Say a command from the list it prints, e.g. "gear up" or
#      "flaps landing". It should speak the read-back out loud.
#   5. Say "copilot stop" to finish. Or press Ctrl+C.
#
# If it speaks the read-back, Phase 1 passes. If it hears you but
# stays silent, that is the Dec 15 speech stall again — tell Arlo
# exactly what printed and what spoke.

import os
import sys
import time

import yaml

try:
    from listener import Listener
    from speaker import Speaker
except ImportError as e:
    # A missing library should print a plain instruction, not a
    # wall of traceback — John runs this on the sim PC.
    print(f"Missing library: {e}", file=sys.stderr)
    print("Run: pip install -r requirements.txt", file=sys.stderr)
    sys.exit(1)

_HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    with open(os.path.join(_HERE, "tbm850.yaml"), encoding="utf-8") as f:
        profile = yaml.safe_load(f)
    # Phrase -> read-back, from the same fixed list Phase 2 will use.
    readbacks = {c["phrase"]: c["readback"] for c in profile["commands"]}

    speaker = Speaker()

    # The listener is created first so on_heard can pause it while
    # the speaker talks — otherwise the mic hears its own read-back
    # ("flaps up" -> speaks "flaps up" -> hears it again, forever).
    # This was the Dec 15 loop. Pause, speak, wait, then resume.
    try:
        listener = Listener()
    except RuntimeError as e:
        print(e, file=sys.stderr)
        speaker.stop()
        sys.exit(1)

    speaker.say("Phase 1 test ready. Say a command.")

    def on_heard(phrase):
        if phrase == "copilot stop":
            listener.pause()
            speaker.say("Copilot stopping.")
            speaker.wait_until_done()
            speaker.stop()
            print("Stopped. Phase 1 test finished.", flush=True)
            os._exit(0)
        # Echo only — no sim command is sent in this test.
        listener.pause()
        speaker.say(readbacks.get(phrase, f"Heard: {phrase}"))
        speaker.wait_until_done()
        time.sleep(0.3)
        listener.resume()

    try:
        listener.start(on_heard)
    finally:
        speaker.stop()
        print("Phase 1 test finished.", flush=True)


if __name__ == "__main__":
    main()
