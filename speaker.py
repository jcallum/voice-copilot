# speaker.py — Phase 1: the voice that talks back.
#
# One job: speak a line out loud, without talking over itself.
#
# HOW IT WORKS
#   speaker = Speaker()
#   speaker.say("Gear up")        # speaks it, and prints it too
#   speaker.say("Flaps landing")
#   speaker.stop()                # call when the app is shutting down
#
# Lines go into a queue and are spoken one at a time, in order, so a
# read-back, a checklist item and a callout never talk over each other.
#
# THE DEC 15 FIX — READ THIS BEFORE CHANGING ANYTHING
# On John's sim PC (Python 3.13) pyttsx3 only spoke the first line,
# then went silent while still printing. The spike test on Dec 15
# proved it: it spoke the aircraft name, then nothing — not even
# "Spike finished" on Ctrl+C — while the flap changes kept printing.
# Creating a FRESH speech engine for each line works around that,
# so that is what this file does. Do not "tidy" it back to one
# shared engine without re-testing on the sim PC first.

import queue
import threading

import pyttsx3


def _speak_once(text):
    """Speak one line with a fresh engine, and print it too."""
    print(text, flush=True)
    try:
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
        engine.stop()
    except Exception as e:
        # Speech failing must never crash the app — the printed
        # line is still there to read in the terminal.
        print(f"(speech failed: {e})", flush=True)


def say(text):
    """Speak one line right now. Simple version, for scripts."""
    _speak_once(text)


class Speaker:
    """Speaks lines one at a time, in order, from a queue.

    Use this in the real app. The main program keeps one Speaker
    and calls say() whenever anything needs speaking.
    """

    def __init__(self):
        self._lines = queue.Queue()
        self._stopped = False
        self._worker = threading.Thread(target=self._run, daemon=True)
        self._worker.start()

    def say(self, text):
        """Queue a line to be spoken. Returns straight away."""
        if not self._stopped:
            self._lines.put(text)

    def wait_until_done(self):
        """Wait until every queued line has been spoken."""
        self._lines.join()

    def stop(self):
        """Stop the speaker. Call once, when the app shuts down."""
        self._stopped = True
        self._lines.put(None)  # wakes the worker so it can finish
        self._worker.join(timeout=5)

    def _run(self):
        while True:
            text = self._lines.get()
            try:
                if text is None:
                    return
                _speak_once(text)
            finally:
                self._lines.task_done()


if __name__ == "__main__":
    # Quick test: run "python speaker.py" and it should speak
    # these two lines, one after the other. No sim needed.
    speaker = Speaker()
    speaker.say("Speaker test. Line one.")
    speaker.say("Line two. If you heard both, the speaker works.")
    speaker.wait_until_done()
    speaker.stop()
