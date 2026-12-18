# listener.py — Phase 1: the ears.
#
# Always listening, no push-to-talk, no wake word — that is what
# John decided on Nov 28, 2026. The safety comes from the fixed
# grammar: Vosk is only allowed to hear the phrases in tbm850.yaml
# (plus "copilot stop"). Anything else is ignored.
#
# HOW IT WORKS
#   listener = Listener()                 # loads the Vosk model
#   listener.start(on_heard)              # on_heard(phrase) is called
#                                         # for each phrase it hears
#   ...                                   # press Ctrl+C to stop
#   listener.stop()
#
# on_heard only gets EXACT phrases from the fixed list, heard with
# confidence at or above min_confidence (0.7, from tbm850.yaml).
# Quiet or mumbled speech below that is printed and ignored, so a
# half-heard word can never trigger a command.
#
# THE MODEL (download once, on the sim PC — it is NOT in the repo):
#   1. Download https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
#      (about 40 MB, the small English model)
#   2. Unzip it inside the voice-copilot folder, so you get a folder
#      called vosk-model-small-en-us-0.15 next to this file.
#
# THE MICROPHONE: this file uses sounddevice to read the mic
# (pip install sounddevice — now in requirements.txt). Vosk itself
# only understands audio; it does not open the microphone.

import json
import os
import sys

import yaml

try:
    import sounddevice as sd
except ImportError:
    sd = None

try:
    from vosk import KaldiRecognizer, Model
except ImportError:
    KaldiRecognizer = None
    Model = None

# Where this file lives — the model folder and tbm850.yaml sit next to it.
_HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(_HERE, "vosk-model-small-en-us-0.15")
PROFILE_PATH = os.path.join(_HERE, "tbm850.yaml")
SAMPLE_RATE = 16000  # Vosk needs 16 kHz mono audio.


def load_phrases(profile_path=PROFILE_PATH, extra_phrases=None):
    """Read the fixed command phrases from tbm850.yaml.

    Returns (phrases, min_confidence). "copilot stop" is always
    added — it is the kill phrase, not a sim command.

    extra_phrases: extra fixed phrases to listen for, e.g. the
    checklist phrases main_checklist.py adds. Added Dec 15, 2026
    for Phase 4; default None keeps the Phase 2 behaviour exactly
    as it was — main.py passes nothing and hears nothing extra.
    """
    with open(profile_path, encoding="utf-8") as f:
        profile = yaml.safe_load(f)
    phrases = [c["phrase"] for c in profile.get("commands", [])]
    for phrase in extra_phrases or []:
        if phrase not in phrases:
            phrases.append(phrase)
    phrases.append("copilot stop")
    confidence = profile.get("listening", {}).get("min_confidence", 0.7)
    return phrases, confidence


class Listener:
    """Listens on the microphone and calls back on fixed phrases."""

    def __init__(self, model_dir=MODEL_DIR, profile_path=PROFILE_PATH,
                 extra_phrases=None):
        if KaldiRecognizer is None or Model is None:
            raise RuntimeError(
                "Vosk is not installed. Run: pip install -r requirements.txt"
            )
        if sd is None:
            raise RuntimeError(
                "sounddevice is not installed. "
                "Run: pip install -r requirements.txt"
            )
        if not os.path.isdir(model_dir):
            raise RuntimeError(
                f"Vosk model not found at {model_dir}\n"
                "Download vosk-model-small-en-us-0.15.zip from "
                "https://alphacephei.com/vosk/models/ and unzip it "
                "inside the voice-copilot folder."
            )
        self.phrases, self.min_confidence = load_phrases(
            profile_path, extra_phrases)
        print(f"Listening for {len(self.phrases)} phrases "
              f"(confidence >= {self.min_confidence}):", flush=True)
        for phrase in self.phrases:
            print(f"  - {phrase}", flush=True)

        self._model = Model(model_dir)
        # The grammar tells Vosk: only these exact phrases count.
        # That is what keeps stray speech from triggering anything.
        grammar = json.dumps(self.phrases)
        self._recognizer = KaldiRecognizer(self._model, SAMPLE_RATE, grammar)
        self._stream = None
        self._callback = None
        # Dec 15 fix: the speaker feeds back into the mic. While the
        # app is speaking, pause() discards anything heard, and a
        # 3-second cooldown stops the same phrase repeating itself.
        self._paused = False
        self._last_heard = {}
        # Dec 17 fix: pause()/resume() call recognizer.Reset() from
        # the main thread while _on_audio() may be mid-AcceptWaveform
        # in the mic callback thread. That race can corrupt the
        # recognizer and raise "Failed to process waveform" in the
        # callback. A lock keeps Reset and AcceptWaveform apart.
        import threading
        self._lock = threading.Lock()

    def pause(self):
        """Stop acting on heard phrases (e.g. while speaking)."""
        self._paused = True
        with self._lock:
            try:
                self._recognizer.Reset()
            except Exception:
                pass

    def resume(self):
        """Start acting on heard phrases again."""
        self._paused = False
        with self._lock:
            try:
                self._recognizer.Reset()
            except Exception:
                pass

    def start(self, on_heard):
        """Start listening. on_heard(phrase) is called per phrase.

        This blocks until stop() is called or Ctrl+C is pressed,
        so call it from the main thread.
        """
        self._callback = on_heard
        self._stream = sd.RawInputStream(
            samplerate=SAMPLE_RATE, blocksize=8000, dtype="int16",
            channels=1, callback=self._on_audio,
        )
        self._stream.start()
        print("Listening... say a command, or 'copilot stop' to stop.",
              flush=True)
        try:
            # Keep the main thread alive while the mic callback runs.
            import time
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()

    def stop(self):
        """Stop listening and close the microphone."""
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

    def _on_audio(self, indata, frames, time_info, status):
        if status:
            print(f"(mic status: {status})", flush=True)
        # Dec 17 fix: a bad audio chunk (or a Reset landing mid-call)
        # used to raise "Failed to process waveform" inside this
        # callback, which sounddevice just swallows. Catch it here
        # instead: lose that one chunk, keep listening.
        try:
            with self._lock:
                accepted = self._recognizer.AcceptWaveform(bytes(indata))
                result = json.loads(self._recognizer.Result()) if accepted else None
        except Exception as e:
            print(f"(mic: dropped one audio chunk: {e})", flush=True)
            return
        if result:
            self._handle_result(result)

    def _handle_result(self, result):
        text = result.get("text", "").strip().lower()
        if not text:
            return
        if self._paused:
            return
        # Ignore the same phrase repeated within 3 seconds — that is
        # almost always the speaker echoing itself into the mic.
        import time
        now = time.time()
        if now - self._last_heard.get(text, 0) < 3.0:
            print(f"Ignored (repeat): {text!r}", flush=True)
            return
        self._last_heard[text] = now
        # Average word confidence, if Vosk reported any.
        words = result.get("result", [])
        confidences = [w.get("conf", 1.0) for w in words if "conf" in w]
        confidence = (sum(confidences) / len(confidences)) if confidences else 1.0
        if text in self.phrases and confidence >= self.min_confidence:
            print(f"Heard: {text} (confidence {confidence:.2f})", flush=True)
            if self._callback:
                self._callback(text)
        else:
            print(f"Ignored: {text!r} (confidence {confidence:.2f})",
                  flush=True)


if __name__ == "__main__":
    # Quick test: run "python listener.py" and say a command.
    # It prints what it heard. No sim needed, nothing is sent
    # to the sim — this is ears only.
    def echo(phrase):
        print(f">>> {phrase}", flush=True)

    try:
        listener = Listener()
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    listener.start(echo)
