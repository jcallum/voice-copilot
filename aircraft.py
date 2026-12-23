# aircraft.py — which aircraft is the copilot flying?
#
# Dec 22, 2026: two steps John asked for, in one file so they can
# be tested offline (no mic, no MSFS, no pyttsx3 needed here):
#
#   1. The TBM checklist folder is now checklists-tbm/, next to
#      checklists-bonanza/, instead of the bare "checklists/".
#      The folder is renamed on the sim PC; the paths live in
#      tbm850.yaml, so no code here names a checklist folder.
#   2. Plain "python main.py" auto-detects the aircraft from the
#      sim title at startup, instead of always defaulting to
#      the TBM. An explicit name still wins:
#      "python main.py bonanza" flies the Bonanza even if the
#      sim has something else loaded, and "python main.py tbm"
#      forces the TBM.
#
# MATCHING: the sim title is matched on its start, not the whole
# string. The Bonanza title carries the tail number
# ("Black Square A36 Bonanza Professional N6TQ"), so an exact
# match would never fire; the TBM title is the full
# "Black Square TBM 850 Feather Red" but a prefix match also
# covers another TBM livery. Anything unrecognised — no sim,
# no flight loaded, another aircraft — defaults to the TBM,
# exactly as plain "python main.py" behaved before.

import os
import sys

# Aircraft name -> profile file, relative to this folder.
PROFILES = {
    "tbm": "tbm850.yaml",
    "tbm850": "tbm850.yaml",
    "bonanza": "bonanza.yaml",
    "be36": "bonanza.yaml",
}

# Sim title prefix -> aircraft name. Order matters: check the
# Bonanza first, so a title starting with "Black Square A36
# Bonanza Professional" is never mistaken for anything else.
TITLE_PREFIXES = (
    ("Black Square A36 Bonanza Professional", "bonanza"),
    ("Black Square TBM 850", "tbm"),
)

DEFAULT_NAME = "tbm"


def decode_title(title):
    """Sim title as a plain string.

    SimConnect returns TITLE as bytes, e.g.
    b"Black Square A36 Bonanza Professional N6TQ" — and
    str() on that gives "b'Black Square ...'", which no
    prefix matches, so a Bonanza was wrongly detected as
    a TBM. Decode bytes first.
    """
    if title is None:
        return None
    if isinstance(title, (bytes, bytearray)):
        try:
            return bytes(title).decode("utf-8", "ignore").strip()
        except Exception:
            return None
    text = str(title).strip()
    # Defensive: a title already stringified as "b'...'"
    if text.startswith("b'") and text.endswith("'"):
        return text[2:-1]
    return text


def detect_profile_name(title):
    """Aircraft name for a sim title, or the TBM default.

    None, blank, or an unrecognised title -> "tbm".
    """
    text = decode_title(title)
    if text:
        for prefix, name in TITLE_PREFIXES:
            if text.startswith(prefix):
                return name
    return DEFAULT_NAME


def profile_path_for(argv, here=None):
    """Profile file for the aircraft named on the command line.

    No argument, or "tbm" -> tbm850.yaml. "bonanza" (or "be36")
    -> bonanza.yaml. Anything else is refused loudly, so a
    typo cannot silently start the wrong aircraft.
    """
    here = here or os.path.dirname(os.path.abspath(__file__))
    name = argv[1].lower() if len(argv) > 1 else DEFAULT_NAME
    if name not in PROFILES:
        print(f"Unknown aircraft {argv[1]!r} — use 'tbm' or "
              f"'bonanza'.", file=sys.stderr)
        sys.exit(2)
    return os.path.join(here, PROFILES[name])


def probe_sim(sim_link_cls, profile_path):
    """Connect to the sim once and return (link, title).

    sim_link_cls is SimLink, or None when SimConnect is not
    installed. The link is left connected for the caller to
    keep using — do not open a second connection for the same
    flight. Returns (None, None) when there is no sim, no
    flight loaded, or the connection fails; the caller then
    defaults to the TBM, and checklists still work.
    """
    if sim_link_cls is None:
        return None, None
    try:
        link = sim_link_cls(profile_path)
    except Exception:
        return None, None
    try:
        if not link.connect(quiet=True):
            return None, None
        return link, decode_title(link.get("TITLE"))
    except Exception:
        return None, None


def select_profile(argv, sim_link_cls, here=None):
    """Pick the aircraft profile for this run.

    Returns (name, profile_path, sim, title):
      - an explicit name on the command line wins, and sim is
        None — main.py connects it normally, as before;
      - with no name, the sim is probed once and the title
        picks the aircraft; sim is the connected link (or None
        when there is no sim), for main.py to keep using.
    """
    here = here or os.path.dirname(os.path.abspath(__file__))
    if len(argv) > 1:
        return (argv[1].lower(), profile_path_for(argv, here),
                None, None)
    tbm_path = os.path.join(here, PROFILES[DEFAULT_NAME])
    sim, title = probe_sim(sim_link_cls, tbm_path)
    name = detect_profile_name(title)
    return name, os.path.join(here, PROFILES[name]), sim, title
