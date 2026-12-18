# main_checklist.py — Phase 4: checklists by voice.
#
# The voice version of the checklist runner. No sim connection —
# checklists are read aloud only, the app never acts on an item
# by itself. Run it on its own, or alongside main.py in a second
# terminal (both listen on the same mic; the fixed grammar keeps
# them from clashing — see the note at the bottom).
#
# HOW TO RUN IT (on the sim PC):
#   1. In the voice-copilot folder: python main_checklist.py
#   2. Say a checklist name, e.g. "start before takeoff checklist"
#      or just "checklist before takeoff".
#   3. It speaks each item, e.g. "Flight controls, check".
#      Say one of these after each item:
#        checked   (also: check, next) — item done, next one
#        repeat    — hear the item again
#        skip      — move on without confirming
#        stop checklist — end this checklist early
#   4. When it finishes it says "Checklist complete", then waits
#      for the next checklist name.
#   5. Say "copilot stop" to finish. Or press Ctrl+C.
#
# HOW IT FITS TOGETHER
#   mic -> listener.py (Vosk, fixed grammar: checklist phrases
#   added on top of the Phase 2 commands) -> a phrase
#   -> checklist.py (speaks the item, waits for your reply)
#   -> speaker.py reads it back.
#
# THE DEC 15 FIX, KEPT HERE — DO NOT "TIDY" IT AWAY:
#   The speaker feeds back into the mic: the app hears its own
#   spoken item and triggers a reply to itself. So this file
#   PAUSES the listener while speaking, waits until the line is
#   done, sleeps 0.3 seconds, then resumes listening. listener.py
#   also ignores the same phrase repeated within 3 seconds, as a
#   second line of defence.
#
# NOTE ON RUNNING TWO APPS AT ONCE: main.py (commands) and this
# file both listen for "copilot stop", and both add it to their
# grammar. That is fine — each one stops itself when it hears it.
# The command phrases ("gear up" etc.) are also in this file's
# grammar, but while a checklist is running they are ignored;
# while no checklist is running they are printed and ignored too.
# If you want commands AND checklists in one app, that is a later
# step — tell Arlo.

import os
import sys
import threading
import time

import yaml

from checklist import CHECKED_WORDS, REPEAT_WORDS, SKIP_WORDS, STOP_WORDS
from checklist import all_response_phrases, load_checklists, start_phrases
from listener import Listener
from speaker import Speaker

_HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(_HERE, "tbm850.yaml")


def main():
    with open(PROFILE_PATH, encoding="utf-8") as f:
        profile = yaml.safe_load(f)
    checklists = load_checklists(PROFILE_PATH)

    # The phrases this app listens for, on top of the Phase 2
    # commands: two ways to start each checklist, plus the replies
    # after each item. "copilot stop" is already in the base list.
    extra_phrases = []
    start_map = {}  # phrase -> checklist key
    for key in checklists:
        for phrase in start_phrases(key):
            extra_phrases.append(phrase)
            start_map[phrase] = key
    extra_phrases += ["checked", "check", "next", "repeat", "skip",
                      "stop checklist"]
    # The expected responses themselves must be in the grammar,
    # or Vosk forces them into the nearest phrase it knows —
    # "set" was heard as "checked". Built from the checklist
    # files, so John's edits are picked up automatically.
    extra_phrases += all_response_phrases(checklists)

    speaker = Speaker()
    try:
        listener = Listener(extra_phrases=extra_phrases)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        speaker.stop()
        sys.exit(1)

    # The listener calls on_heard from the mic thread; the main
    # thread runs the checklist and waits for replies on this
    # event. One reply at a time, in order.
    reply_event = threading.Event()
    reply_box = {"phrase": None}
    stop_flag = {"stop": False}

    def speak(text):
        """Speak one line, with the listener paused so the mic
        cannot hear its own spoken item (Dec 15 feedback fix)."""
        listener.pause()
        speaker.say(text)
        speaker.wait_until_done()
        time.sleep(0.3)
        listener.resume()

    def wait_response():
        """Wait until on_heard delivers a phrase, then return it."""
        reply_event.clear()
        reply_event.wait()
        return reply_box["phrase"]

    def on_heard(phrase):
        if phrase == "copilot stop":
            stop_flag["stop"] = True
            reply_box["phrase"] = "copilot stop"
            reply_event.set()
            return
        # A reply only counts while a checklist is running; a start
        # phrase only counts while idle. Anything else is printed
        # and ignored (e.g. a sim command said by mistake).
        if state["running"]:
            # Pass every heard phrase through to the checklist:
            # the expected response itself (e.g. "Auto") is a
            # valid answer, as are checked / repeat / skip / stop.
            # checklist.py decides; anything else makes it ask again.
            reply_box["phrase"] = phrase
            reply_event.set()
        else:
            if phrase in start_map:
                reply_box["phrase"] = phrase
                reply_event.set()
            else:
                print(f"Ignored: {phrase!r} — say a checklist name, "
                      f"e.g. 'checklist before takeoff'.", flush=True)

    state = {"running": False}

    def run_one(checklist):
        state["running"] = True
        try:
            return checklist.run(speak, wait_response)
        finally:
            state["running"] = False

    # The listener blocks, so it runs in its own thread and the
    # main thread runs the checklists.
    listener_thread = threading.Thread(
        target=listener.start, args=(on_heard,), daemon=True)
    listener_thread.start()

    speaker.say("Checklist copilot ready. Say a checklist name.")
    speaker.wait_until_done()
    print("Checklist copilot ready. Say a checklist name, e.g. "
          "'checklist before takeoff', or 'copilot stop' to stop.",
          flush=True)
    print("Checklists: " + ", ".join(
        c.name for c in checklists.values()), flush=True)

    try:
        while True:
            reply_event.clear()
            reply_event.wait()
            if stop_flag["stop"]:
                break
            phrase = reply_box["phrase"]
            key = start_map.get(phrase)
            if key is None:
                continue
            result = run_one(checklists[key])
            if stop_flag["stop"]:
                break
            if result == "complete":
                print("Say another checklist name, or 'copilot stop'.",
                      flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        speak("Copilot stopping.")
        listener.stop()
        speaker.stop()
        print("Checklist copilot finished.", flush=True)


if __name__ == "__main__":
    main()
