# sim.py — Phase 2: the link to the simulator.
#
# One job: talk to MSFS through SimConnect. Read the aircraft state,
# and send the events listed in tbm850.yaml. Nothing here decides
# what to do — that is commands.py. Nothing here speaks — that is
# speaker.py.
#
# HOW IT WORKS
#   sim = SimLink()                 # connects to MSFS
#   sim.state()                     # dict of gear, flaps, speed, lights...
#   sim.send_event("GEAR_UP")       # sends one event to the sim
#   sim.close()                     # call when the app shuts down
#
# WHAT THE LIBRARY ACTUALLY GIVES US (SimConnect 0.4.26, checked
# Dec 15, 2026 against the installed package):
#   - SimConnect() connects to MSFS on this PC.
#   - AircraftRequests(sm, _time=500) reads sim variables with
#     .get("NAME"). _time is how long a value is cached, in
#     milliseconds — 500 ms here so verification polling sees
#     fresh numbers instead of 2-second-old ones.
#   - sm.map_to_sim_event(b"NAME") registers any SimConnect event
#     name with the sim, and sm.send_event(evnt, DWORD(value))
#     sends it. This is the same call the library's own Event
#     class uses, so it works for every event in tbm850.yaml —
#     including TAXI_LIGHTS_SET and NAV_LIGHTS_SET, which are real
#     MSFS events but are missing from this library's own event
#     list (so AircraftEvents.find() would return None for them).
#
# TWO GOTCHAS, MARKED TODO BELOW — CONFIRM IN THE SIM:
#   1. FLAPS_SET does NOT take a handle index. It takes a value
#      from 0 to 16383 (0 = fully up, 16383 = fully down). The
#      profile lists flap positions as 0, 1, 2, so this file maps
#      them to 0, 8192, 16383. If the TBM's middle detent does not
#      land on 8192, the mapping needs adjusting.
#   2. TAXI_LIGHTS_SET / NAV_LIGHTS_SET are sent through
#      map_to_sim_event directly (see above). If the sim ignores
#      them, the fallback is TOGGLE_TAXI_LIGHTS / TOGGLE_NAV_LIGHTS
#      sent only when the current light state differs from the
#      one asked for — the toggle events ARE in the library list.

import time

import yaml
from SimConnect import DWORD, AircraftRequests, SimConnect

# Where this file lives — tbm850.yaml sits next to it.
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(_HERE, "tbm850.yaml")

# TODO (confirm in the sim): FLAPS_SET takes 0-16383, not a handle
# index. Mapping the profile's 0/1/2 detents to 0/8192/16383 assumes
# the middle detent is halfway. Check the flap lever in the sim
# after saying "flaps takeoff" — if it lands on the wrong detent,
# adjust these numbers.
FLAPS_SET_VALUES = {0: 0, 1: 8192, 2: 16383}


class SimLink:
    """The SimConnect link. Connects, reads state, sends events."""

    def __init__(self, profile_path=PROFILE_PATH):
        with open(profile_path, encoding="utf-8") as f:
            self.profile = yaml.safe_load(f)
        self.sm = None
        self.aq = None
        self._events = {}  # event name -> mapped SimConnect event

    def connect(self):
        """Connect to MSFS. Returns True if connected, False if not.

        Only works while MSFS is running with a flight loaded, on
        this same PC.
        """
        try:
            self.sm = SimConnect()
        except Exception as e:
            print(f"Could not connect to the simulator: {e}", flush=True)
            return False
        # 500 ms cache, so verification polling sees fresh numbers.
        self.aq = AircraftRequests(self.sm, _time=500)
        title = self.get("TITLE")
        expected = self.profile.get("aircraft", {}).get("sim_title")
        if title:
            print(f"Connected. Aircraft is {title}.", flush=True)
            if expected and title != expected:
                print(f"(Note: profile expects {expected!r}.)", flush=True)
        else:
            print("Connected to the simulator.", flush=True)
        return True

    def close(self):
        """Close the SimConnect link. Call once, on shutdown."""
        if self.sm is not None:
            try:
                self.sm.exit()
            except Exception:
                pass
            self.sm = None
            self.aq = None

    # -- reading state -------------------------------------------------

    def get(self, name):
        """Read one sim variable by name. Returns None if unknown."""
        if self.aq is None:
            return None
        try:
            return self.aq.get(name)
        except Exception:
            return None

    def state(self):
        """Current aircraft state, as a plain dict.

        Values are None when the sim did not answer for that one.
        Light values are True/False.
        """
        def as_bool(value):
            return None if value is None else bool(value)

        return {
            "title": self.get("TITLE"),
            "gear_pct": self.get("GEAR_TOTAL_PCT_EXTENDED"),
            "gear_handle": self.get("GEAR_HANDLE_POSITION"),
            "flaps_index": self.get("FLAPS_HANDLE_INDEX"),
            "airspeed": self.get("AIRSPEED_INDICATED"),
            "alt_agl": self.get("PLANE_ALT_ABOVE_GROUND"),
            "on_ground": as_bool(self.get("SIM_ON_GROUND")),
            "light_landing": as_bool(self.get("LIGHT_LANDING_ON")),
            "light_taxi": as_bool(self.get("LIGHT_TAXI_ON")),
            "light_strobe": as_bool(self.get("LIGHT_STROBE_ON")),
            "light_nav": as_bool(self.get("LIGHT_NAV_ON")),
            "pitot_heat": as_bool(self.get("PITOT_HEAT")),
        }

    def gear_is_up(self):
        """True when the gear is fully up (0% extended)."""
        pct = self.get("GEAR_TOTAL_PCT_EXTENDED")
        return pct is not None and pct <= 1

    def gear_is_down(self):
        """True when the gear is fully down (100% extended)."""
        pct = self.get("GEAR_TOTAL_PCT_EXTENDED")
        return pct is not None and pct >= 99

    # -- sending events ------------------------------------------------

    def send_event(self, event_name, value=0):
        """Send one SimConnect event to the sim.

        event_name is the MSFS event name, e.g. "GEAR_UP".
        value is the event data — 0/1 for on/off events, and for
        FLAPS_SET it is the handle index (0, 1 or 2), which is
        mapped to the 0-16383 range the sim expects (see above).
        Returns True if the sim accepted the event.
        """
        if self.sm is None:
            return False
        if event_name == "FLAPS_SET":
            # TODO: confirm the 0/8192/16383 mapping in the sim.
            value = FLAPS_SET_VALUES.get(value, value)
        if event_name not in self._events:
            mapped = self.sm.map_to_sim_event(event_name.encode())
            if mapped is None:
                print(f"(Could not map event {event_name})", flush=True)
                return False
            self._events[event_name] = mapped
        try:
            return bool(self.sm.send_event(
                self._events[event_name], DWORD(int(value))))
        except Exception as e:
            print(f"(Sending {event_name} failed: {e})", flush=True)
            return False

    def wait_for(self, check, timeout=5.0, interval=0.5):
        """Poll check() until it returns True, or the timeout runs
        out. check is a function taking no arguments. Returns True
        if the check passed in time, False if it timed out.
        """
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                if check():
                    return True
            except Exception:
                pass
            time.sleep(interval)
        return False


if __name__ == "__main__":
    # Quick test: run "python sim.py" with MSFS running and a
    # TBM 850 flight loaded. It prints the current state and exits.
    sim = SimLink()
    if sim.connect():
        for key, value in sim.state().items():
            print(f"  {key}: {value}")
        sim.close()
    else:
        print("Is MSFS running with a flight loaded?")
