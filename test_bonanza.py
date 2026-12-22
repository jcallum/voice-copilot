# test_bonanza.py — Bonanza wiring test, typed and offline.
#
# No mic, no MSFS. It loads bonanza.yaml the way main.py does
# with "python main.py bonanza", and checks the things that
# must be true before John flies it:
#   - 8 checklists, 50 items, every item with a response;
#   - the Bonanza speeds (Vr 71, Vfe 123, Vfa 154) and the
#     callout thresholds (Vr 71, minimums 200 ft);
#   - the command table loads, and the callout watcher loads
#     the Bonanza profile without error;
#   - the TBM profile still loads unchanged (default run).
#
# Run it in the voice-copilot folder:
#   python test_bonanza.py
# It should print PASS.

import os
import sys

import yaml

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

from callouts import CalloutWatcher
from checklist import load_checklists
from commands import CommandTable

EXPECTED = {
    "before_start": 12,
    "after_start": 5,
    "before_takeoff": 6,
    "after_takeoff": 3,
    "descent": 4,
    "landing": 4,
    "after_landing": 5,
    "securing": 11,
}


def main():
    with open(os.path.join(_HERE, "bonanza.yaml"), encoding="utf-8") as f:
        profile = yaml.safe_load(f)

    # 1. Checklists: the 8 revised files, 50 items, all with responses.
    checklists = load_checklists(os.path.join(_HERE, "bonanza.yaml"))
    assert list(checklists) == list(EXPECTED), (
        f"checklist keys {list(checklists)} != {list(EXPECTED)}")
    for key, count in EXPECTED.items():
        assert len(checklists[key]) == count, (
            f"{key}: {len(checklists[key])} items, expected {count}")
        for item, response in checklists[key].items:
            assert item.strip(), f"{key}: blank item"
            assert response.strip(), f"{key}: {item!r} has no response"
    total = sum(len(c) for c in checklists.values())
    assert total == 50, f"total {total} items, expected 50"

    # 2. Speeds and callouts are the Bonanza's, not the TBM's.
    speeds = profile["speeds"]
    assert speeds["vr"] == 71, f"Vr {speeds['vr']}, expected 71"
    assert speeds["vfe"] == 123, f"Vfe {speeds['vfe']}, expected 123"
    assert speeds["vfa"] == 154, f"Vfa {speeds['vfa']}, expected 154"
    assert profile["callouts"]["takeoff"]["vr_kias"] == 71
    assert profile["callouts"]["landing"]["minimums_ft_agl"] == 200

    # 3. Commands and callouts load from the Bonanza profile.
    table = CommandTable(profile)
    assert "gear up" in table.phrases()
    assert "flaps landing" in table.phrases()
    watcher = CalloutWatcher(
        os.path.join(_HERE, "bonanza.yaml"),
        speak=lambda text: None,
        get_state=lambda: {},
        busy=lambda: False)
    assert watcher.vr == 71, f"watcher Vr {watcher.vr}, expected 71"

    # 4. The TBM default is untouched: same 8 checklists, same speeds.
    with open(os.path.join(_HERE, "tbm850.yaml"), encoding="utf-8") as f:
        tbm = yaml.safe_load(f)
    tbm_lists = load_checklists(os.path.join(_HERE, "tbm850.yaml"))
    assert len(tbm_lists) == 8, f"TBM has {len(tbm_lists)} checklists"
    assert tbm["speeds"]["vr"] == 85, f"TBM Vr {tbm['speeds']['vr']}"

    print("PASS — Bonanza wired: 8 checklists, 50 items, "
          "Vr 71 / Vfe 123 / Vfa 154, TBM default unchanged.")


if __name__ == "__main__":
    main()
