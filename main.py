# main.py — the voice copilot, merged: commands + checklists in one app.
#
# Merged Dec 16, 2026. Before this, commands (Phase 2) and
# checklists (Phase 4) were two separate programs in two terminals
# with two listeners on the same mic. Now there is one app, one
# terminal, one mic, one Listener, one Speaker, one SimLink.
#
# HOW TO RUN IT (on the sim PC):
#   1. In the voice-copilot folder: python main.py
#      MSFS is optional at startup: checklists work without it.
#      Commands need MSFS running with a TBM 850 flight loaded.
#   2. Idle, say either:
#        - a sim command, e.g. "gear up" or "flaps landing" — it
#          runs in the sim with the Phase 2 safety checks and
#          verification, and speaks the read-back; or
#        - a checklist name, e.g. "checklist before takeoff" or
#          "start before takeoff checklist" — it reads that
#          checklist aloud, one item at a time.
#   3. During a checklist, answer each item with the expected
#      response (e.g. "set", "auto", "on"), or "checked" (also
#      "check" or "next"), "repeat", "skip", or "stop checklist".
#      A sim command said during a checklist is printed and
#      ignored — it is not run in the sim.
#   4. Say "copilot stop" to finish, from either state.
#      Or press Ctrl+C.
#
# HOW IT FITS TOGETHER
#   mic -> listener.py (Vosk, fixed grammar only) -> a phrase
#   -> this file (idle: command or checklist start;
#      in a checklist: reply) -> commands.py / sim.py (MSFS)
#      or checklist.py (read aloud) -> speaker.py reads back.
#
# NO SIM, NO PROBLEM (for checklists): the app starts even if
# MSFS is not running. If a sim command is said with no sim
# connection, it speaks "Simulator is not connected" and does
# nothing in the sim. Checklists never touch the sim.
#
# NOT IN THIS APP (later steps, kept in mind only):
#   - Sim-verified checklist items: the copilot checking the sim
#     state for an item (e.g. nav lights) instead of asking the
#     pilot. Not built yet.
#   - Monitoring callouts (Phase 3): built Dec 18, 2026, in
#     callouts.py — "airspeed alive", "positive rate", and so on.
#     They only speak; they never act. See below.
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
#
# THE DEC 16 CHECKLIST FIXES, KEPT HERE:
#   - Only the challenge is spoken, not the expected response
#     (checklist.py: speak_text returns the item only).
#   - The finish line names the checklist, e.g.
#     "Landing checklist complete" (checklist.py).
#   - The listener grammar includes all checklist response
#     variants (checklist.all_response_phrases), so "set" is
#     heard as "set", not forced into "checked".

import os
import sys
import threading
import time

import yaml

from callouts import CalloutWatcher
from checklist import all_response_phrases, load_checklists, start_phrases
from commands import CommandTable
from listener import Listener
from speaker import Speaker

try:
    from sim import SimLink
except ImportError:
    # SimConnect is not installed on this machine (e.g. the
    # programming PC). Checklists still work; sim commands
    # simply report "Simulator is not connected".
    SimLink = None

_HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(_HERE, "tbm850.yaml")


def main():
    with open(PROFILE_PATH, encoding="utf-8") as f:
        profile = yaml.safe_load(f)
    checklists = load_checklists(PROFILE_PATH)
    table = CommandTable(profile)

    # Checklist start phrases, plus the replies after each item.
    # "copilot stop" is already in the base grammar (listener.py).
    start_map = {}  # phrase -> checklist key
    extra_phrases = []
    for key in checklists:
        for phrase in start_phrases(key):
            extra_phrases.append(phrase)
            start_map[phrase] = key
    extra_phrases += ["checked", "check", "next", "repeat", "skip",
                      "stop checklist"]
    # The expected responses themselves must be in the grammar,
    # or Vosk forces them into the nearest phrase it knows —
    # "set" was heard as "checked" (Dec 16). Built from the
    # checklist files, so John's edits are picked up automatically.
    extra_phrases += all_response_phrases(checklists)

    speaker = Speaker()

    # Try the sim, but do not exit if MSFS is not running —
    # checklists still work without it.
    sim = None
    sim_connected = False
    if SimLink is not None:
        sim = SimLink()
        sim_connected = sim.connect()
    if not sim_connected:
        print("No simulator connection — checklists work, "
              "sim commands will say so.", flush=True)

    try:
        listener = Listener(extra_phrases=extra_phrases)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        speaker.stop()
        if sim is not None:
            sim.close()
        return

    # The listener calls on_heard from the mic thread; the main
    # thread runs commands and checklists and waits for phrases
    # on this event. One phrase at a time, in order.
    reply_event = threading.Event()
    reply_box = {"phrase": None}
    stop_flag = {"stop": False}
    state = {"running": False}  # True while a checklist is running

    def speak(text):
        """Speak one line, with the listener paused so the mic
        cannot hear its own read-back (Dec 15 feedback fix)."""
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
        if state["running"]:
            # During a checklist, a sim command is printed and
            # ignored — it is not run, and it is not handed to
            # the checklist as a reply either.
            if phrase in table.phrases():
                print(f"Ignored during checklist: {phrase!r}",
                      flush=True)
                return
            # Everything else goes to the checklist: the expected
            # response itself (e.g. "set"), checked / repeat /
            # skip / stop. checklist.py decides; anything else
            # makes it ask the item again.
            reply_box["phrase"] = phrase
            reply_event.set()
            return
        # Idle: any phrase is delivered to the main loop, which
        # decides whether it is a checklist start or a command.
        reply_box["phrase"] = phrase
        reply_event.set()

    def run_command(phrase):
        """Run one sim command, or say plainly there is no sim."""
        if not sim_connected:
            print(f"Heard {phrase!r} -> no simulator connection",
                  flush=True)
            speak("Simulator is not connected.")
            return
        ok, message = table.run(phrase, sim)
        print(f"Heard {phrase!r} -> {message}", flush=True)
        speak(message)

    def run_one(checklist):
        state["running"] = True
        try:
            return checklist.run(speak, wait_response)
        finally:
            state["running"] = False

    # The listener blocks, so it runs in its own thread and the
    # main thread runs commands and checklists.
    listener_thread = threading.Thread(
        target=listener.start, args=(on_heard,), daemon=True)
    listener_thread.start()

    # Phase 3 callouts (Dec 18, 2026): a background thread that
    # watches the sim and speaks monitoring callouts. It uses the
    # same speak() helper as everything else, so its speech is
    # paused out of the mic like a read-back. It only speaks —
    # it never sends anything to the sim. No sim, no watcher:
    # checklists still work on their own.
    watcher = None
    if sim_connected:
        watcher = CalloutWatcher(
            PROFILE_PATH, speak, sim.state,
            busy=lambda: state["running"])
        watcher.start()

    if sim_connected:
        speaker.say("Copilot ready. Say a command or a checklist name.")
    else:
        speaker.say("Copilot ready. No simulator connected. "
                    "Say a checklist name.")
    speaker.wait_until_done()
    print("Copilot ready. Say a command (e.g. 'gear up'), or a "
          "checklist name (e.g. 'checklist before takeoff'), "
          "or 'copilot stop' to stop.", flush=True)
    print("Checklists: " + ", ".join(
        c.name for c in checklists.values()), flush=True)
    if not sim_connected:
        print("No simulator connection: sim commands will be "
              "refused until MSFS is running.", flush=True)

    try:
        while True:
            reply_event.clear()
            reply_event.wait()
            if stop_flag["stop"]:
                break
            phrase = reply_box["phrase"]
            if phrase is None:
                continue
            if phrase in start_map:
                result = run_one(checklists[start_map[phrase]])
                if stop_flag["stop"]:
                    break
                if result == "complete":
                    print("Say a command, another checklist name, "
                          "or 'copilot stop'.", flush=True)
            elif phrase in table.phrases():
                run_command(phrase)
            else:
                print(f"Ignored: {phrase!r} — say a command, "
                      f"e.g. 'gear up', or a checklist name, "
                      f"e.g. 'checklist before takeoff'.", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        if watcher is not None:
            watcher.stop()
        # Do not call speak() here: the listener may already be
        # stopping, and speak() pauses it. Say it directly.
        speaker.say("Copilot stopping.")
        speaker.wait_until_done()
        listener.stop()
        speaker.stop()
        if sim is not None:
            sim.close()
        print("Copilot finished.", flush=True)


if __name__ == "__main__":
    main()
