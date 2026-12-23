# checklist.py — Phase 4: read checklists aloud, one item at a time.
#
# This is the checklist phase, built Dec 15, 2026. John said that
# evening "We'll get to Phase 3 tomorrow. Maybe checklist?" — so
# checklists came next, ahead of the monitoring callouts (Phase 3).
#
# HOW IT WORKS
#   checklists = load_checklists()          # all 8, from tbm850.yaml
#   checklist = checklists["before_takeoff"]
#   checklist.run(say, wait_response)       # speaks each item, waits
#
#   say(text)           — speaks a line (and prints it). Any callable
#                         that takes one string, e.g. speaker.say.
#   wait_response()     — returns what the pilot said or typed, as a
#                         plain string: "checked", "repeat", "skip"
#                         or "stop". The caller owns the mic/keyboard.
#
# WHAT IT DOES, ITEM BY ITEM
#   1. Speaks the item as "Item, Response" — e.g. "Parking brake, set".
#   2. Waits for the pilot to say "checked" (also "check" or "next").
#   3. "repeat" speaks the item again. "skip" moves on without
#      confirming. "stop checklist" (or "copilot stop") ends the
#      checklist early.
#   4. At the end it speaks "Checklist complete".
#
# NO SIM CONNECTION. Checklists are read aloud only — the app never
# acts on a checklist item by itself. Nothing here touches MSFS.
#
# THE FILES
#   Checklist files are plain text, one line per item — in
#   checklists-tbm/ for the TBM, checklists-bonanza/ for the Bonanza:
#       Item: Response
#   Lines starting with # are comments, blank lines are ignored.
#   John can edit them in any text editor — no code changes needed.
#   The file list lives in tbm850.yaml under "checklists:".

import os

import yaml

# Where this file lives — tbm850.yaml sits next to it.
_HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(_HERE, "tbm850.yaml")

# What the pilot can say (or type) after each item. "check" and
# "next" mean the same as "checked" — if Vosk hears one for the
# other, nothing goes wrong, because they all do the same thing.
CHECKED_WORDS = ("checked", "check", "next")
REPEAT_WORDS = ("repeat",)
SKIP_WORDS = ("skip",)
STOP_WORDS = ("stop", "stop checklist", "copilot stop")

# Single words that must NOT count on their own as a checklist
# response, even though they appear in a multi-word response.
# Dec 22, 2026: "high" — from "High RPM" — was in the grammar
# as a bare word, and cockpit static kept triggering it, hundreds
# of times a flight, flooding the log. The pilot should say the
# full "high rpm", which stays in the grammar. "high" alone now
# does nothing, in a checklist or idle.
_SINGLE_WORD_EXCLUDE = {"high"}

# Words a pilot says in full that a checklist file abbreviates.
# e.g. the file says "FULL FWD", the pilot says "full forward".
_EXPANSIONS = {
    "fwd": "forward",
    "std": "standard",
    "reqd": "required",
    "alt": "altitude",
}


def response_variants(response):
    """All spoken forms that count as this expected response.

    Splits "Check/ON" into "check" and "on", expands abbreviations
    ("full fwd" -> "full forward"), and keeps the file wording too.
    Used both to build the listener grammar and to accept a reply.
    """
    variants = set()
    whole = str(response).strip().lower().replace("/", " ")
    variants.add(whole)
    expanded = " ".join(_EXPANSIONS.get(w, w) for w in whole.split())
    variants.add(expanded)
    # Each slash-separated alternative, e.g. "check" and "on".
    for alt in str(response).split("/"):
        alt = alt.strip().lower()
        if alt:
            variants.add(alt)
            variants.add(" ".join(_EXPANSIONS.get(w, w)
                                  for w in alt.split()))
    # Individual words, so "set" alone counts for "3 set", and
    # "down" counts for "down 3 green" — the pilot need not say
    # the whole phrase.
    for word in whole.split():
        if word in _SINGLE_WORD_EXCLUDE:
            continue
        variants.add(word)
        variants.add(_EXPANSIONS.get(word, word))
    variants.discard("")
    # Bare "high" never counts, whole or split — see
    # _SINGLE_WORD_EXCLUDE above. Say "high rpm", or "checked".
    variants.discard("high")
    return sorted(variants)


def all_response_phrases(checklists):
    """Every response variant from every checklist, for the
    listener grammar. Without these in the grammar, Vosk can only
    hear the 38 command/checklist phrases, so "set" gets forced
    into the nearest phrase it knows — usually "checked"."""
    phrases = set()
    for checklist in checklists.values():
        for _item, response in checklist.items:
            phrases.update(response_variants(response))
    return sorted(phrases)


def display_name(key):
    """Checklist key -> spoken name, e.g. "before_takeoff" -> "Before Takeoff"."""
    return key.replace("_", " ").title()


def start_phrases(key):
    """Voice phrases that start this checklist, e.g.
    "start before takeoff checklist" and "checklist before takeoff"."""
    name = key.replace("_", " ").lower()
    return [f"start {name} checklist", f"checklist {name}"]


class Checklist:
    """One checklist, loaded from a plain-text file."""

    def __init__(self, key, path):
        self.key = key
        self.name = display_name(key)
        self.path = path
        self.items = []  # list of (item, response)
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if ":" in line:
                    item, response = line.split(":", 1)
                    self.items.append((item.strip(), response.strip()))
                else:
                    # A line with no colon: the item, with no response.
                    print(f"Warning: no ':' in {path}: {line!r}", flush=True)
                    self.items.append((line, ""))

    def __len__(self):
        return len(self.items)

    def speak_text(self, item, response):
        """How an item is spoken: the challenge only, e.g.
        "Auxiliary fuel pump" — not the expected response.
        The pilot answers with the response, e.g. "Auto"."""
        return item

    def run(self, say, wait_response):
        """Run the checklist.

        say(text) speaks a line; wait_response() returns the pilot's
        reply as a string. Returns "complete" or "stopped".
        """
        total = len(self.items)
        # Dec 16, 2026: the spoken start line has NO item count —
        # "Starting Landing checklist.", not "Starting Landing
        # checklist, 14 items." The count still shows in the
        # terminal line below. Dec 17 (TBM Test 2) the count came
        # back because the sim PC was still running the older
        # checklist.py — the merged app only copies main.py, so
        # this file must be copied over too.
        say(f"Starting {self.name} checklist.")
        print(f"--- {self.name} checklist ({total} items) ---", flush=True)
        for number, (item, response) in enumerate(self.items, start=1):
            text = self.speak_text(item, response)
            while True:
                print(f"[{number}/{total}] {item}: {response}", flush=True)
                say(text)
                reply = (wait_response() or "").strip().lower()
                print(f"Heard: {reply!r}", flush=True)
                if reply in CHECKED_WORDS or reply in response_variants(response):
                    break  # confirmed — either "checked", or the
                    # expected response itself, e.g. "set" or "auto"
                if reply in REPEAT_WORDS:
                    print("Repeating that item.", flush=True)
                    continue  # speak the same item again
                if reply in SKIP_WORDS:
                    print("Skipped.", flush=True)
                    break  # move on without confirming
                if reply in STOP_WORDS:
                    say("Checklist stopped.")
                    print(f"--- {self.name} checklist stopped "
                          f"at item {number}/{total} ---", flush=True)
                    return "stopped"
                # Anything else: ask again, same item.
                say("Say the response, or checked, repeat, skip, "
                    "or stop checklist.")
        say(f"{self.name} checklist complete.")
        print(f"--- {self.name} checklist complete ---", flush=True)
        return "complete"


def load_checklists(profile_path=PROFILE_PATH):
    """Load all checklists named in tbm850.yaml.

    Returns an ordered dict: key -> Checklist, in the order they
    appear in the yaml (before_start first, securing last).
    """
    with open(profile_path, encoding="utf-8") as f:
        profile = yaml.safe_load(f)
    folder = os.path.dirname(os.path.abspath(profile_path))
    checklists = {}
    for key, rel_path in profile.get("checklists", {}).items():
        path = rel_path if os.path.isabs(rel_path) else os.path.join(folder, rel_path)
        checklists[key] = Checklist(key, path)
    return checklists


if __name__ == "__main__":
    # Quick check: run "python checklist.py" and it lists every
    # checklist with its item count. No mic, no sim, no speech.
    # "python checklist.py bonanza" lists the Bonanza ones instead.
    import sys

    name = sys.argv[1].lower() if len(sys.argv) > 1 else "tbm"
    path = {"tbm": "tbm850.yaml", "bonanza": "bonanza.yaml"}.get(name)
    if path is None:
        print("Unknown aircraft — use 'tbm' or 'bonanza'.", file=sys.stderr)
        sys.exit(2)
    checklists = load_checklists(os.path.join(_HERE, path))
    for key, checklist in checklists.items():
        print(f"{checklist.name}: {len(checklist)} items")
    print(f"Total: {sum(len(c) for c in checklists.values())} items")
