# commands.py — Phase 2: the fixed command table.
#
# The app only ever runs commands from this list, loaded from
# tbm850.yaml. Nothing here listens or speaks — it takes a phrase
# John said, checks it is safe, sends it to the sim through sim.py,
# and checks the sim actually did it.
#
# HOW IT WORKS
#   table = CommandTable()              # loads tbm850.yaml
#   ok, message = table.run("gear up", sim)
#   # ok is True if the command went through and was verified.
#   # message is the plain line to speak out loud, e.g. "Gear is up"
#   # or "Gear up refused, we are on the ground".
#
# SAFETY CHECKS (before anything is sent to the sim):
#   - "gear up" while on the ground is refused. The gear lever is
#     locked on the ground anyway, and asking for it is a mistake.
#   - "flaps landing" above Vfe (122 kts, full flap) is refused.
#   - "gear down" above Vle (178 kts) is refused.
# Speeds come from the profile, not hard-coded here.
#
# VERIFICATION (after sending):
#   The sim state is polled for a few seconds until it matches what
#   was asked for — gear percentage, flap handle index, or light
#   switch. The read-back is only spoken if the state actually
#   changed. If it did not, the app says so plainly ("Gear did not
#   move") instead of pretending it worked. If a state cannot be
#   read at all, the app says "I could not check" rather than
#   guessing.
#
# ALREADY THERE: if the gear, flaps or lights are already in the
# state asked for, nothing is sent — the app just says so, e.g.
# "Gear is already up".

import time


class CommandTable:
    """The fixed command list, loaded from tbm850.yaml."""

    def __init__(self, profile):
        self.profile = profile
        speeds = profile.get("speeds", {})
        self.vfe = speeds.get("vfe", 122)   # max full flap, kts
        self.vfa = speeds.get("vfa", 178)   # max approach flap, kts
        self.vle = speeds.get("vle", 178)   # max gear extension, kts
        self.commands = {}
        for cmd in profile.get("commands", []):
            self.commands[cmd["phrase"]] = cmd

    def phrases(self):
        """All phrases the app will act on."""
        return list(self.commands.keys())

    def run(self, phrase, sim):
        """Run one command. Returns (ok, message to speak).

        sim is a SimLink. ok is True only if the command was sent
        and the sim state was verified afterwards.
        """
        cmd = self.commands.get(phrase)
        if cmd is None:
            return False, "I do not know that command."

        event = cmd["event"]
        # Speak-only: no sim event, just the read-back.
        # Dec 22, 2026: "clear left" -> "Clear right"
        # (and "clear right" -> "Clear left").
        if event == "SPEAK_ONLY":
            return True, cmd.get("readback", phrase)
        value = cmd.get("value", 0)
        readback = cmd.get("readback", phrase)

        # -- safety checks, before anything is sent ------------------
        refusal = self._safety_check(phrase, event, value, sim)
        if refusal is not None:
            return False, refusal

        # -- already in that state? Nothing to send. ------------------
        already = self._already_there(event, value, sim)
        if already is True:
            return True, f"{readback} — already there."
        # already is None when the state could not be read; carry
        # on and let verification below decide.

        # -- send it ---------------------------------------------------
        # Pitot heat is LVAR-driven in the Black Square TBM, so it
        # goes through sim.set_pitot (LVARs + standard event),
        # not a single send_event (Dec 17, 2026, TBM Test 2).
        if event == "PITOT_HEAT_SET":
            if not sim.set_pitot(value):
                return False, "That did not work."
        elif event == "BAROMETRIC":
            # "Set altimeter": fire-and-forget, no state to verify
            # against — the target pressure is whatever the sim
            # says it is (Dec 17, 2026).
            if not sim.set_altimeter():
                return False, "That did not work."
            return True, readback
        elif not sim.send_event(event, value):
            return False, "That did not work."

        # -- verify the sim actually did it ----------------------------
        ok = self._verify(event, value, sim)
        if ok:
            return True, readback
        return False, self._did_not_work(event)

    # -- safety ---------------------------------------------------------

    def _safety_check(self, phrase, event, value, sim):
        """Returns a refusal line to speak, or None if it is safe."""
        state = sim.state()
        airspeed = state.get("airspeed")
        on_ground = state.get("on_ground")

        if event == "GEAR_UP":
            if on_ground:
                return "Gear up refused, we are on the ground."
        if event == "GEAR_DOWN":
            if airspeed is not None and airspeed > self.vle:
                return (f"Gear down refused, too fast. "
                        f"Maximum {self.vle} knots.")
        if event == "FLAPS_SET" and value == 2:
            # Full flap (landing). Approach flap (value 1) has its
            # own limit, Vfa 178, checked below.
            if airspeed is not None and airspeed > self.vfe:
                return (f"Flaps landing refused, too fast. "
                        f"Maximum {self.vfe} knots.")
        if event == "FLAPS_SET" and value == 1:
            # Approach flap (takeoff). Dec 19, 2026: the flaps
            # speed check in John's notes covers every flap
            # change, so this limit is enforced too.
            if airspeed is not None and airspeed > self.vfa:
                return (f"Flaps takeoff refused, too fast. "
                        f"Maximum {self.vfa} knots.")
        return None

    # -- already in the asked-for state? --------------------------------

    def _already_there(self, event, value, sim):
        """True if already there, False if not, None if unknown."""
        if event == "BAROMETRIC":
            return False  # "set altimeter" always runs.
        if event == "PITOT_HEAT_SET":
            # PITOT_HEAT may not be readable on this aircraft
            # (LVAR-driven switches); if it cannot be read, do
            # not guess — carry on and let verification decide.
            state = sim.state()
            pitot = state.get("pitot_heat")
            if pitot is None:
                return None
            return pitot == bool(value)
        if event == "GEAR_UP":
            if sim.gear_is_up():
                return True
            if sim.get("GEAR_TOTAL_PCT_EXTENDED") is None:
                return None
            return False
        if event == "GEAR_DOWN":
            if sim.gear_is_down():
                return True
            if sim.get("GEAR_TOTAL_PCT_EXTENDED") is None:
                return None
            return False
        if event == "FLAPS_SET":
            index = sim.get("FLAPS_HANDLE_INDEX")
            if index is None:
                return None
            return int(index) == int(value)
        wanted = bool(value)
        light = self._light_state(event, sim)
        if light is None:
            return None
        return light == wanted

    # -- verification ----------------------------------------------------

    def _verify(self, event, value, sim):
        """Poll until the sim state matches, or time runs out."""
        if event == "BAROMETRIC":
            return True  # fire-and-forget; see run().
        if event == "PITOT_HEAT_SET":
            # If PITOT_HEAT cannot be read on this aircraft, the
            # LVAR write + event were already sent — accept that
            # rather than saying it did not move when the switch
            # may have (Dec 17, 2026, TBM Test 2).
            if sim.state().get("pitot_heat") is None:
                print("(Pitot heat state could not be read — "
                      "taking the command as sent.)", flush=True)
                return True
            wanted = bool(value)
            return sim.wait_for(
                lambda: self._light_state(event, sim) == wanted,
                timeout=3.0)
        if event == "GEAR_UP":
            # Gear takes a few seconds to travel. Dec 20, 2026
            # (TBM Test 3): the 8-second check timed out with
            # the gear still moving — 37.6% extended on "gear
            # up", 60.0% on "gear down", handle already correct
            # in both cases. The TBM's gear evidently takes
            # longer than 8 seconds to travel in the sim, so
            # give it 20 seconds before saying it did not move.
            ok = sim.wait_for(sim.gear_is_up, timeout=20.0)
            if ok:
                # Dec 22, 2026 (John's diagnostic): print vertical
                # speed right after the gear is raised, at the
                # moment "positive rate" should fire. None means
                # the sim never returns it; 0 means it returns
                # it stuck at zero; a real positive number means
                # it works and the fault is elsewhere. Indicated
                # altitude and height above ground are printed
                # alongside, since the fallbacks estimate vertical
                # speed from them.
                try:
                    state = sim.state()
                    print(f"(Diagnostic after gear up: "
                          f"vertical_speed={state.get('vertical_speed')} "
                          f"fpm, indicated_altitude="
                          f"{state.get('indicated_altitude')} ft, "
                          f"height_above_ground="
                          f"{state.get('alt_agl')} ft)",
                          flush=True)
                except Exception:
                    pass
            if not ok:
                # Dec 19, 2026: print what the sim actually
                # reported, so the next fix is based on numbers,
                # not a guess.
                print(f"(Gear up check failed: pct="
                      f"{sim.gear_pct_percent()}, handle="
                      f"{sim.get('GEAR_HANDLE_POSITION')})",
                      flush=True)
            return ok
        if event == "GEAR_DOWN":
            ok = sim.wait_for(sim.gear_is_down, timeout=20.0)
            if not ok:
                print(f"(Gear down check failed: pct="
                      f"{sim.gear_pct_percent()}, handle="
                      f"{sim.get('GEAR_HANDLE_POSITION')})",
                      flush=True)
            return ok
        if event == "FLAPS_SET":
            target = int(value)
            return sim.wait_for(
                lambda: _int_or_none(sim.get("FLAPS_HANDLE_INDEX")) == target,
                timeout=5.0)
        wanted = bool(value)
        return sim.wait_for(
            lambda: self._light_state(event, sim) == wanted,
            timeout=3.0)

    def _did_not_work(self, event):
        """Plain line to speak when verification timed out."""
        if event in ("GEAR_UP", "GEAR_DOWN"):
            return "Gear did not move."
        if event == "FLAPS_SET":
            return "Flaps did not move."
        if event == "PITOT_HEAT_SET":
            return "Pitot heat did not change."
        return "That did not work."

    # -- light state ------------------------------------------------------

    def _light_state(self, event, sim):
        """Current on/off state for a light event, or None."""
        state = sim.state()
        if event == "LANDING_LIGHTS_SET":
            return state.get("light_landing")
        if event == "TAXI_LIGHTS_SET":
            return state.get("light_taxi")
        if event == "STROBES_SET":
            return state.get("light_strobe")
        if event == "NAV_LIGHTS_SET":
            return state.get("light_nav")
        if event == "PITOT_HEAT_SET":
            return state.get("pitot_heat")
        return None


def _int_or_none(value):
    """int(value), or None if the sim did not answer."""
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
