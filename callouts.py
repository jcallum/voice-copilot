# callouts.py — Phase 3: monitoring callouts.
#
# Built Dec 18, 2026. The copilot watches the sim and speaks
# pilot-monitoring callouts, the same ones a human pilot monitoring
# would say. Informational ONLY — it never sends any event to the
# sim and never acts on a callout by itself. After "positive rate"
# it asks "gear up?" and waits: the pilot must say "gear up" as a
# normal command. The watcher never raises the gear itself.
#
# HOW IT WORKS
#   watcher = CalloutWatcher(profile_path, speak, sim.state,
#                            busy=lambda: checklist_running)
#   watcher.start()          # polls the sim twice a second, in a
#                            # background thread
#   watcher.stop()           # call once, on shutdown
#
#   speak(text)  — the same speak-with-pause helper main.py uses
#                  (pauses the listener while speaking, so the mic
#                  cannot hear the callout and trigger itself).
#   get_state()  — a function returning sim.state() (a plain dict).
#   busy()       — returns True while a checklist is running. The
#                  watcher holds its callouts until the checklist
#                  finishes, instead of talking over it.
#
# THRESHOLDS come from tbm850.yaml, callouts section — no speeds
# are hard-coded here. "V1" is NOT in the profile, so it is never
# called. The gear-not-down warning in the yaml is still a TODO
# and is not built here.
#
# WHEN EACH CALLOUT SPEAKS (once per takeoff / approach):
#   Takeoff, in order:
#     "airspeed alive" — on the ground roll, at 40 kt.
#     "rotate"         — at Vr (85 kt).
#     "V2"             — at V2 (110 kt).
#     "positive rate"  — airborne, vertical speed above 100 fpm.
#     "gear up?"       — once, right after "positive rate".
#   Landing, in descending order:
#     "1000 to go", "500", "minimums" (200 ft), "100"
#     — as the aircraft descends through those heights AGL.
#     "sink rate"      — if vertical speed is below -1000 fpm
#     while below 1000 ft AGL. At most once every 10 seconds
#     while the condition holds.
#   Dec 19, 2026 (from John's "Notes for Copilot Project" Doc):
#     "1000 to go to [target altitude]" — when descending to
#     the autopilot's selected altitude, once, 1000 ft above it.
#     Landing-rate verdict at touchdown — from the vertical
#     speed just before touchdown, e.g. under 100 fpm:
#     "That was butter Captain!", over 500 fpm: "We better get
#     maintenance to check the gear Captain".
#   Dec 20, 2026 (TBM Test 3): if the sim returns no vertical
#     speed at all, it is estimated from the indicated
#     altitude changing between polls — see update().
#
# RESETS: the takeoff flags reset when a new roll starts (on the
# ground, airspeed below 40 kt). The landing flags reset when the
# aircraft climbs back above 1500 ft AGL, and on touchdown. A
# callout is never repeated in the same takeoff or approach —
# except "sink rate", as above. Landing callouts only fire while
# descending (never while climbing out), and never on the ground.

import os
import threading
import time

import yaml

_HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(_HERE, "tbm850.yaml")


def _as_float(value):
    """A sim value as a float, or None if it is missing."""
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class CalloutWatcher:
    """Watches sim state and speaks monitoring callouts."""

    def __init__(self, profile_path=PROFILE_PATH, speak=None,
                 get_state=None, busy=None):
        with open(profile_path, encoding="utf-8") as f:
            profile = yaml.safe_load(f)
        callouts = profile.get("callouts", {})
        takeoff = callouts.get("takeoff", {})
        landing = callouts.get("landing", {})
        self.airspeed_alive = takeoff.get("airspeed_alive_kias", 40)
        self.vr = takeoff.get("vr_kias", 85)
        self.v2 = takeoff.get("v2_kias", 110)
        self.positive_rate_vs = takeoff.get("positive_rate_vs_fpm", 100)
        self.altitude_callouts = sorted(
            landing.get("altitude_callouts_ft_agl", [1000, 500, 100]),
            reverse=True)
        self.minimums = landing.get("minimums_ft_agl", 200)
        self.sink_rate_vs = landing.get("sink_rate_warning_fpm", -1000)
        # Dec 19, 2026: landing-rate verdict bands, from the
        # yaml — each entry is (max descent rate in fpm, text),
        # the last one has no max and catches anything over it.
        self.landing_rate_bands = []
        for band in landing.get("landing_rate", []):
            self.landing_rate_bands.append(
                (band.get("max_fpm"), band.get("text", "")))
        if not self.landing_rate_bands:
            self.landing_rate_bands = [
                (100, "That was butter Captain!"),
                (200, "Nice landing Captain"),
                (300, "Good landing Captain"),
                (400, "Good and firm Captain"),
                (500, "Pretty firm landing Captain"),
                (None, "We better get maintenance to check the "
                       "gear Captain")]
        descent = callouts.get("descent", {})
        self.target_callout_ft = descent.get(
            "target_altitude_callout_ft", 1000)

        # speak(text) speaks a line; get_state() returns sim.state().
        # busy() is True while a checklist is running — callouts
        # wait for it to finish instead of talking over it.
        self._speak = speak if speak is not None else print
        self._get_state = get_state
        self._busy = busy if busy is not None else (lambda: False)

        self._stop_event = threading.Event()
        self._thread = None
        self._pending = []  # callouts due, waiting for a free moment
        self._takeoff_spoken = set()
        self._landing_spoken = set()
        self._gear_prompted = False
        self._above_1500 = False
        self._last_sink_warning = 0.0
        self._prev_alt = None
        self._prev_airspeed = None
        # Dec 19, 2026: previous poll's ground / vertical-speed /
        # indicated-altitude values, for the touchdown verdict and
        # the "1000 to go to [altitude]" callout. _flew is True
        # once the aircraft has actually been airborne above
        # 50 ft since the last touchdown, so a touchdown verdict
        # never fires from a parked or taxiing start.
        self._prev_on_ground = None
        self._prev_vs = None
        self._prev_indicated_alt = None
        self._prev_time = None
        self._flew = False
        self._target_spoken_for = None
        self._last_target = None

    def _landing_rate_text(self, descent_rate_fpm):
        """Verdict for a touchdown at this descent rate (fpm)."""
        for max_fpm, text in self.landing_rate_bands:
            if max_fpm is None or descent_rate_fpm <= max_fpm:
                return text
        return self.landing_rate_bands[-1][1]

    # -- running -------------------------------------------------------

    def start(self):
        """Start polling the sim in a background thread."""
        if self._thread is not None:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        """Stop polling. Call once, on shutdown."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    def _run(self):
        """Poll twice a second until stopped."""
        while not self._stop_event.is_set():
            try:
                if self._get_state is not None:
                    self.update(self._get_state())
                self._speak_pending()
            except Exception as e:
                print(f"(callouts: {e})", flush=True)
            self._stop_event.wait(0.5)

    def _speak_pending(self):
        """Speak any held callouts, in order, if nothing else
        is speaking (no checklist running)."""
        while self._pending and not self._busy():
            text = self._pending.pop(0)
            try:
                self._speak(text)
            except Exception as e:
                print(f"(callout not spoken: {e})", flush=True)

    # -- the logic (also used by test_callouts.py) ---------------------

    def update(self, state, now=None):
        """Check one sim state and queue any callouts due.

        Returns the list of callouts queued by this state (for
        testing). state is a sim.state() dict; now is a time in
        seconds (defaults to time.time()).
        """
        if now is None:
            now = time.time()
        due = []
        airspeed = _as_float(state.get("airspeed"))
        alt = _as_float(state.get("alt_agl"))
        vs = _as_float(state.get("vertical_speed"))
        on_ground = bool(state.get("on_ground"))
        indicated_alt = _as_float(state.get("indicated_altitude"))
        target_alt = _as_float(state.get("autopilot_altitude"))

        # Dec 20, 2026 (TBM Test 3): in the live flight every
        # callout that needs vertical speed failed — no
        # "positive rate", no "sink rate", no landing verdict,
        # no "1000 to go to [target]" — while the airspeed and
        # height callouts (airspeed alive, rotate, V2, 1000 /
        # 500 / minimums / 100) all worked. That pattern points
        # at vertical_speed coming back as None from the sim
        # in flight (it also read None on the ground in the
        # Dec 19 Bonanza sim.py run). Fall back to estimating
        # it from the indicated altitude: how fast the altitude
        # itself is changing, in fpm. The sim's own vertical
        # speed is still used whenever it is actually there;
        # the estimate only fills in when it is missing.
        if vs is None and indicated_alt is not None \
                and self._prev_indicated_alt is not None \
                and self._prev_time is not None \
                and now > self._prev_time:
            dt = now - self._prev_time
            if dt > 0:
                vs = ((indicated_alt - self._prev_indicated_alt)
                      / dt * 60.0)

        # Dec 21, 2026 (TBM Test 4): the Dec 21 flight still had
        # no vertical-speed callout even though test_vs_fallback
        # passes offline, so indicated altitude is evidently
        # missing in flight too — the same way vertical speed is.
        # Height above ground (PLANE_ALT_ABOVE_GROUND) is the one
        # altitude that is proven to come back in flight — the
        # 1000 / 500 / minimums / 100 callouts all fire from it —
        # so estimate vertical speed from that instead when the
        # indicated altitude is missing. It is less exact on
        # approach over sloping ground, but it is good enough for
        # "positive rate", "sink rate" and the landing verdict,
        # which are all informational. The "1000 to go to
        # [target]" callout still needs an indicated altitude,
        # so it stays silent until sim.py gets one back.
        if vs is None and alt is not None \
                and self._prev_alt is not None \
                and self._prev_time is not None \
                and now > self._prev_time:
            dt = now - self._prev_time
            if dt > 0:
                vs = (alt - self._prev_alt) / dt * 60.0

        # Touchdown verdict (Dec 19, 2026): was airborne last
        # poll, on the ground now, and the aircraft really flew
        # (above 50 ft at some point). The rate is the vertical
        # speed just before touchdown — the last airborne poll,
        # since the sim only reports it twice a second.
        if on_ground and self._prev_on_ground is False \
                and self._flew and self._prev_vs is not None \
                and self._prev_vs < -50:
            due.append(self._landing_rate_text(-self._prev_vs))
            self._flew = False

        # Actually airborne above 50 ft: this was a real flight,
        # not a parked or taxiing start.
        if not on_ground and alt is not None and alt > 50:
            self._flew = True

        # A new autopilot target: the "1000 to go" callout for
        # the old target must not carry over to the new one.
        if target_alt != getattr(self, "_last_target", None):
            self._target_spoken_for = None
            self._last_target = target_alt

        # New takeoff roll: on the ground, slow. Start fresh —
        # the next roll gets all its callouts again.
        if on_ground and airspeed is not None \
                and airspeed < self.airspeed_alive:
            self._takeoff_spoken = set()
            self._gear_prompted = False

        # Climbing back above 1500 ft AGL (takeoff, or a go-around):
        # start fresh for the next approach.
        if alt is not None and alt > 1500 and not on_ground:
            self._above_1500 = True
            self._landing_spoken = set()

        # Touchdown: the approach is over; start fresh next time.
        if on_ground:
            self._landing_spoken = set()
            self._above_1500 = False

        # --- Takeoff ---
        # "rotate" and "V2" only count after "airspeed alive" —
        # that anchors them to a real takeoff roll, so they never
        # fire if the app is started mid-cruise.
        if airspeed is not None:
            if on_ground and airspeed >= self.airspeed_alive \
                    and "airspeed alive" not in self._takeoff_spoken:
                due.append("airspeed alive")
                self._takeoff_spoken.add("airspeed alive")
            if "airspeed alive" in self._takeoff_spoken:
                if airspeed >= self.vr \
                        and "rotate" not in self._takeoff_spoken:
                    due.append("rotate")
                    self._takeoff_spoken.add("rotate")
                if airspeed >= self.v2 \
                        and "v2" not in self._takeoff_spoken:
                    due.append("V2")
                    self._takeoff_spoken.add("v2")
        if not on_ground and vs is not None \
                and vs > self.positive_rate_vs \
                and "airspeed alive" in self._takeoff_spoken \
                and "positive rate" not in self._takeoff_spoken:
            due.append("positive rate")
            self._takeoff_spoken.add("positive rate")
        # Ask "gear up?" once, after positive rate — and wait.
        # The pilot says "gear up" as a normal command; the
        # watcher never raises the gear itself.
        if "positive rate" in self._takeoff_spoken \
                and not self._gear_prompted:
            due.append("gear up?")
            self._gear_prompted = True

        # --- Landing ---
        # Only while airborne and descending through a height —
        # never while climbing out, never on the ground. Crossing
        # down is checked against the previous height, so a
        # climb through 500 ft on takeoff stays silent.
        if not on_ground and alt is not None \
                and self._prev_alt is not None:
            for height in self.altitude_callouts:
                key = f"alt {height}"
                if self._prev_alt > height >= alt \
                        and key not in self._landing_spoken:
                    # "1000 to go", then just "500" and "100".
                    due.append("1000 to go" if height == 1000
                               else str(height))
                    self._landing_spoken.add(key)
            if self._prev_alt > self.minimums >= alt \
                    and "minimums" not in self._landing_spoken:
                due.append("minimums")
                self._landing_spoken.add("minimums")
        # "1000 to go to [target altitude]" (Dec 19, 2026):
        # descending to the autopilot's selected altitude —
        # call out once, 1000 ft above it. Only while airborne
        # and descending, and only when an altitude is actually
        # selected (a target of 0 / None stays silent).
        if not on_ground and vs is not None and vs < 0 \
                and indicated_alt is not None \
                and self._prev_indicated_alt is not None \
                and target_alt is not None and target_alt > 0 \
                and self._target_spoken_for != target_alt:
            crossing = target_alt + self.target_callout_ft
            if self._prev_indicated_alt > crossing >= indicated_alt:
                due.append(
                    f"1000 to go to {int(round(target_alt))} feet")
                self._target_spoken_for = target_alt
        # Sink rate: fast descent below 1000 ft AGL. At most once
        # every 10 seconds while it holds — not every poll.
        if not on_ground and alt is not None and alt < 1000 \
                and vs is not None and vs < self.sink_rate_vs \
                and now - self._last_sink_warning >= 10.0:
            due.append("sink rate")
            self._last_sink_warning = now

        self._prev_alt = alt
        self._prev_airspeed = airspeed
        self._prev_on_ground = on_ground
        self._prev_vs = vs
        self._prev_indicated_alt = indicated_alt
        self._prev_time = now
        self._pending.extend(due)
        return due


if __name__ == "__main__":
    # Quick check: run "python callouts.py" — it prints the
    # thresholds it read from tbm850.yaml. No mic, no sim.
    watcher = CalloutWatcher()
    print(f"airspeed alive {watcher.airspeed_alive} kt, "
          f"rotate {watcher.vr} kt, V2 {watcher.v2} kt, "
          f"positive rate above {watcher.positive_rate_vs} fpm")
    print(f"landing callouts at {watcher.altitude_callouts} ft, "
          f"minimums {watcher.minimums} ft, "
          f"sink rate below {watcher.sink_rate_vs} fpm under 1000 ft")
    print(f"1000 to go to target altitude: "
          f"{watcher.target_callout_ft} ft above the autopilot "
          f"selected altitude")
    print("landing-rate verdicts: " +
          ", ".join(f"up to {m} fpm: {t!r}"
                    for m, t in watcher.landing_rate_bands
                    if m is not None) +
          f"; over {watcher.landing_rate_bands[-2][0]} fpm: "
          f"{watcher.landing_rate_bands[-1][1]!r}")
