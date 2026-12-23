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

    def connect(self, quiet=False):
        """Connect to MSFS. Returns True if connected, False if not.

        Only works while MSFS is running with a flight loaded, on
        this same PC.

        quiet=True is for the aircraft auto-detect probe in
        aircraft.py (Dec 22, 2026): it reads the title without
        printing, so the caller can print one line once it knows
        which aircraft was detected — and so a missing sim does
        not print a scary-looking error twice.
        """
        try:
            self.sm = SimConnect()
        except Exception as e:
            if not quiet:
                print(f"Could not connect to the simulator: {e}",
                      flush=True)
            return False
        # 500 ms cache, so verification polling sees fresh numbers.
        self.aq = AircraftRequests(self.sm, _time=500)
        if quiet:
            return True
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

    def get_first(self, *names):
        """Read the first of several names that answers.

        Dec 21, 2026 (TBM Test 4): every variable that returns a
        value in flight uses an underscore name (AIRSPEED_INDICATED,
        PLANE_ALT_ABOVE_GROUND, GEAR_TOTAL_PCT_EXTENDED, ...),
        while the two space-named ones checked so far return None
        (VERTICAL SPEED, KOHLSMAN SETTING MB — the latter also
        None on the ground in the Dec 19 Bonanza run). The
        underscore form is tried first and the space form is the
        fallback, so a name that only answers one way still works,
        and a name that answers neither still returns None.
        """
        for name in names:
            value = self.get(name)
            if value is not None:
                return value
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
            "gear_pct_percent": self.gear_pct_percent(),
            "gear_handle": self.get("GEAR_HANDLE_POSITION"),
            "flaps_index": self.get("FLAPS_HANDLE_INDEX"),
            "airspeed": self.get("AIRSPEED_INDICATED"),
            # Dec 18, 2026 (Phase 3): vertical speed in fpm, for
            # the "positive rate" and "sink rate" callouts.
            # Dec 21, 2026 (Test 4): try the underscore name
            # first — see get_first() above.
            "vertical_speed": self.get_first(
                "VERTICAL_SPEED", "VERTICAL SPEED"),
            "alt_agl": self.get("PLANE_ALT_ABOVE_GROUND"),
            # Dec 19, 2026: for the "1000 to go to [altitude]"
            # callout — indicated altitude, and the autopilot's
            # selected altitude (0 / None when none is set).
            "indicated_altitude": self.get_first(
                "INDICATED_ALTITUDE", "INDICATED ALTITUDE"),
            "autopilot_altitude": self.get_first(
                "AUTOPILOT_ALTITUDE_LOCK_VAR",
                "AUTOPILOT ALTITUDE LOCK VAR"),
            "on_ground": as_bool(self.get("SIM_ON_GROUND")),
            # Dec 22, 2026: for the "Approach stable" callout at
            # 500 ft AGL — bank angle in degrees, throttle lever
            # position 0-100. Either may come back None; the
            # watcher treats a missing value as "cannot check"
            # and simply skips that one item, never as a fault.
            "bank_deg": self.get("PLANE_BANK_DEGREES"),
            "throttle_pct": self.get_first(
                "GENERAL_ENG_THROTTLE_LEVER_POSITION_1",
                "GENERAL ENG THROTTLE LEVER POSITION:1"),
            "light_landing": as_bool(self.get("LIGHT_LANDING_ON")),
            "light_taxi": as_bool(self.get("LIGHT_TAXI_ON")),
            "light_strobe": as_bool(self.get("LIGHT_STROBE_ON")),
            "light_nav": as_bool(self.get("LIGHT_NAV_ON")),
            "pitot_heat": as_bool(self.get("PITOT_HEAT")),
            "pitot_heat_l": self.get("L:var_PitotHeatSwitch_L"),
            "pitot_heat_r": self.get("L:var_PitotHeatSwitch_R"),
            "kohlsman_mb": self.get_first(
                "KOHLSMAN_SETTING_MB", "KOHLSMAN SETTING MB"),
        }

    def gear_pct_percent(self):
        """GEAR_TOTAL_PCT_EXTENDED as 0-100, whatever scale the
        sim actually returns it in.

        Dec 17, 2026 (TBM Test 2): "gear up" said the gear were
        already up when they were down, and "gear down" moved the
        gear but said it did not move. Both symptoms fit the value
        coming back as 0-1 (a fraction) instead of 0-100 (a
        percent): down reads 1.0, which the old code took as
        "1% extended" (already up), and never reached 99, so the
        down check always timed out. Normalise: 0-1 becomes 0-100,
        anything above 1 is already a percent.
        """
        raw = self.get("GEAR_TOTAL_PCT_EXTENDED")
        if raw is None:
            return None
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return None
        return value * 100.0 if value <= 1.0 else value

    def gear_is_up(self):
        """True when the gear is fully up (0% extended).

        Dec 19, 2026: the old check demanded pct <= 1% AND
        handle == 0, and John saw "gear up" move the gear
        in the sim but still say "Gear did not move". The
        TBM's gear evidently does not always settle at
        exactly 0% (a couple of percent, or a handle value
        the old check did not accept, is enough to fail it).
        Treat <= 5% extended as up — the gear is in, for
        any practical purpose — and require the handle to
        agree when it can be read.
        """
        pct = self.gear_pct_percent()
        if pct is None:
            return False
        if pct > 5:
            return False
        handle = self.get("GEAR_HANDLE_POSITION")
        if handle is None:
            return True
        try:
            return int(handle) == 0
        except (TypeError, ValueError):
            return True

    def gear_is_down(self):
        """True when the gear is fully down (100% extended).

        Dec 19, 2026: same tolerance as gear_is_up — treat
        >= 95% extended as down, instead of demanding >= 99%.
        """
        pct = self.gear_pct_percent()
        if pct is None:
            return False
        if pct < 95:
            return False
        handle = self.get("GEAR_HANDLE_POSITION")
        if handle is None:
            return True
        try:
            return int(handle) == 1
        except (TypeError, ValueError):
            return True

    def set_lvar(self, name, value):
        """Set a local variable (L:var) through SimConnect.

        Returns True if the write was accepted, False if the
        library cannot do it or the sim refused it. Used for
        Black Square switches that are LVAR-driven, not standard
        SimConnect events — pitot heat is one (Dec 17, 2026).
        """
        if self.aq is None:
            return False
        setter = getattr(self.aq, "set", None)
        if setter is None:
            return False
        try:
            setter(name, value)
            return True
        except Exception as e:
            print(f"(Setting {name} failed: {e})", flush=True)
            return False

    def set_pitot(self, value):
        """Turn both pitot heaters on (1) or off (0).

        Dec 17, 2026 (TBM Test 2): PITOT_HEAT_SET alone does
        not move the switches. Black Square drives them with
        LVARs — in v1.5, L:var_PitotHeatSwitch_L / _R; in the
        older MobiFlight presets, L:DEICE_Pitot_1 / _2. Try the
        LVARs first (both namings, both heaters), then still
        send the standard event as a fallback. Returns True if
        anything was sent.
        """
        sent = False
        for lvar in ("L:var_PitotHeatSwitch_L", "L:var_PitotHeatSwitch_R",
                     "L:DEICE_Pitot_1", "L:DEICE_Pitot_2"):
            if self.set_lvar(lvar, value):
                sent = True
        if self.send_event("PITOT_HEAT_SET", value):
            sent = True
        return sent

    def set_altimeter(self):
        """Sync the altimeter to the local pressure — the sim's
        "Set Altimeter" command, the same as pressing B.
        Event BAROMETRIC, Dec 17, 2026."""
        return self.send_event("BAROMETRIC", 0)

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
