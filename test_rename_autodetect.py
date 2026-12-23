# test_rename_autodetect.py — rename + auto-detect test, typed and offline.
#
# Dec 22, 2026: the TBM checklist folder is checklists-tbm/
# (renamed from checklists/), and plain "python main.py"
# auto-detects the aircraft from the sim title. No mic, no
# MSFS, no pyttsx3 needed: aircraft.py has no heavy imports,
# and the sim probe is tested with a fake SimLink.
#
# Run it in the voice-copilot folder, AFTER renaming the
# folder and copying this zip in:
#   python test_rename_autodetect.py
# It should print PASS.
#
# It checks:
#   1. tbm850.yaml points at checklists-tbm/, bonanza.yaml at
#      checklists-bonanza/ — and both sets load: TBM 8
#      checklists, 57 items; Bonanza 8 checklists, 50 items.
#   2. Title -> aircraft: the Bonanza title with its tail
#      number, the TBM title, no title, and an unknown
#      aircraft all pick the right profile (TBM default).
#   3. Explicit names still work, and a typo is refused.
#   4. The probe: a fake sim returning a Bonanza title is
#      detected, a failed connection defaults to TBM, and an
#      explicit name never probes the sim at all.

import os
import sys

import yaml

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

from aircraft import (DEFAULT_NAME, PROFILES, detect_profile_name,
                      profile_path_for, probe_sim, select_profile)
from checklist import load_checklists


class FakeLink:
    """Stand-in for SimLink: records what the probe asked."""

    calls = []

    def __init__(self, profile_path):
        self.profile_path = profile_path
        self.title = FakeLink.next_title
        FakeLink.calls.append(self)

    def connect(self, quiet=False):
        assert quiet is True, "probe must connect quietly"
        if FakeLink.next_title is False:
            return False
        return True

    def get(self, name):
        assert name == "TITLE"
        return self.title


def main():
    # 1. Yaml paths, and both checklist sets load.
    with open(os.path.join(_HERE, "tbm850.yaml"),
              encoding="utf-8") as f:
        tbm = yaml.safe_load(f)
    assert all(v.startswith("checklists-tbm/")
               for v in tbm["checklists"].values()), (
        f"TBM checklist paths: {tbm['checklists']}")
    assert os.path.isdir(os.path.join(_HERE, "checklists-tbm")), (
        "checklists-tbm/ folder is missing — rename checklists/ first")
    assert not os.path.exists(os.path.join(_HERE, "checklists")), (
        "old checklists/ folder is still there — rename it")
    tbm_lists = load_checklists(os.path.join(_HERE, "tbm850.yaml"))
    assert len(tbm_lists) == 8, f"TBM has {len(tbm_lists)} checklists"
    assert sum(len(c) for c in tbm_lists.values()) == 57, (
        "TBM item count changed")
    with open(os.path.join(_HERE, "bonanza.yaml"),
              encoding="utf-8") as f:
        bon = yaml.safe_load(f)
    assert all(v.startswith("checklists-bonanza/")
               for v in bon["checklists"].values())
    bon_lists = load_checklists(os.path.join(_HERE, "bonanza.yaml"))
    assert len(bon_lists) == 8, f"Bonanza has {len(bon_lists)} checklists"
    assert sum(len(c) for c in bon_lists.values()) == 50, (
        "Bonanza item count changed")

    # 2. Title -> aircraft.
    assert detect_profile_name(
        "Black Square TBM 850 Feather Red") == "tbm"
    assert detect_profile_name("Black Square TBM 850") == "tbm"
    assert detect_profile_name(
        "Black Square A36 Bonanza Professional N6TQ") == "bonanza"
    assert detect_profile_name(
        "Black Square A36 Bonanza Professional") == "bonanza"
    # SimConnect returns TITLE as bytes — the Dec 22 bug:
    # str(b"...") starts with "b'", so the Bonanza title
    # matched nothing and defaulted to the TBM.
    assert detect_profile_name(
        b"Black Square A36 Bonanza Professional N6TQ") == "bonanza"
    assert detect_profile_name(
        b"Black Square TBM 850 Feather Red") == "tbm"
    assert detect_profile_name(None) == DEFAULT_NAME
    assert detect_profile_name("") == DEFAULT_NAME
    assert detect_profile_name("Asobo C172 Skyhawk") == DEFAULT_NAME

    # 3. Explicit names, and a typo refused.
    assert profile_path_for(["main.py"], _HERE).endswith("tbm850.yaml")
    assert profile_path_for(["main.py", "tbm"], _HERE).endswith(
        "tbm850.yaml")
    assert profile_path_for(["main.py", "bonanza"], _HERE).endswith(
        "bonanza.yaml")
    assert profile_path_for(["main.py", "be36"], _HERE).endswith(
        "bonanza.yaml")
    try:
        profile_path_for(["main.py", "cessna"], _HERE)
    except SystemExit as e:
        assert e.code == 2, f"typo exit code {e.code}, expected 2"
    else:
        raise AssertionError("unknown aircraft was not refused")

    # 4. Probe + selection, with a fake sim.
    FakeLink.calls = []
    FakeLink.next_title = b"Black Square A36 Bonanza Professional N6TQ"
    name, path, sim, title = select_profile(
        ["main.py"], FakeLink, _HERE)
    assert name == "bonanza", f"detected {name}, expected bonanza"
    assert path.endswith("bonanza.yaml")
    assert sim is FakeLink.calls[0], "probe link was not returned"
    assert title == "Black Square A36 Bonanza Professional N6TQ", (
        f"probe title was not decoded: {title!r}")
    FakeLink.calls = []
    FakeLink.next_title = "Black Square TBM 850 Feather Red"
    name, path, sim, title = select_profile(
        ["main.py"], FakeLink, _HERE)
    assert name == "tbm" and path.endswith("tbm850.yaml")
    FakeLink.calls = []
    FakeLink.next_title = False  # connect() fails: no sim
    name, path, sim, title = select_profile(
        ["main.py"], FakeLink, _HERE)
    assert name == "tbm" and sim is None and title is None, (
        "failed probe must default to TBM with no sim link")
    FakeLink.calls = []
    FakeLink.next_title = "Black Square TBM 850 Feather Red"
    name, path, sim, title = select_profile(
        ["main.py", "bonanza"], FakeLink, _HERE)
    assert name == "bonanza" and sim is None, (
        "explicit name must not probe the sim")
    assert FakeLink.calls == [], "explicit name probed the sim"
    name, path, sim, title = select_profile(
        ["main.py"], None, _HERE)
    assert name == "tbm" and sim is None, (
        "no SimConnect installed must default to TBM")

    print("PASS — checklists-tbm/ renamed (TBM 8/57, Bonanza 8/50), "
          "auto-detect picks Bonanza/TBM from the sim title, "
          "explicit names still win, no-sim defaults to TBM.")


if __name__ == "__main__":
    main()
