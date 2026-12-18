# diag_gear_pitot.py — Dec 17, 2026, TBM Test 2 diagnostic.
#
# Run this on the sim PC with MSFS running and a TBM 850 flight
# loaded. No mic, no speech, nothing is changed except the pitot
# test in step 3 — and that only flips pitot heat on, then off.
#
#   python diag_gear_pitot.py
#
# It prints, in plain numbers:
#   1. gear: the raw GEAR_TOTAL_PCT_EXTENDED value, the handle,
#      and what the app now makes of them (up / down / moving).
#      Run it once with the gear down, once with the gear up —
#      the two runs tell us what scale the sim returns.
#   2. pitot: PITOT_HEAT, and the two LVAR namings, before and
#      after trying each way of turning pitot heat on — LVAR
#      var_PitotHeatSwitch_L/_R, LVAR DEICE_Pitot_1/_2, and the
#      standard PITOT_HEAT_SET event. Whichever one moves the
#      cockpit switches is the one to keep; tell Arlo which line
#      changed the switches.
#   3. altimeter: the KOHLSMAN setting before and after the
#      BAROMETRIC event ("set altimeter").
#
# Send Arlo the whole terminal output (copy with Ctrl+Shift+C
# in Windows Terminal, or right-click > Select All).

import time

from sim import SimLink


def show(sim, label):
    state = sim.state()
    print(f"\n-- {label} --", flush=True)
    for key in ("gear_pct", "gear_pct_percent", "gear_handle",
                "pitot_heat", "pitot_heat_l", "pitot_heat_r",
                "kohlsman_mb", "airspeed", "on_ground"):
        print(f"  {key}: {state.get(key)}", flush=True)
    print(f"  gear_is_up: {sim.gear_is_up()}", flush=True)
    print(f"  gear_is_down: {sim.gear_is_down()}", flush=True)


def main():
    sim = SimLink()
    if not sim.connect():
        print("Is MSFS running with a flight loaded?")
        return

    show(sim, "as found (note the gear position in the sim)")

    # Pitot, one method at a time, so we can see which moves it.
    print("\nTrying pitot heat ON, LVAR var_PitotHeatSwitch_L/_R ...",
          flush=True)
    sim.set_lvar("L:var_PitotHeatSwitch_L", 1)
    sim.set_lvar("L:var_PitotHeatSwitch_R", 1)
    time.sleep(2)
    show(sim, "after var_PitotHeatSwitch LVARs = 1")

    print("\nTrying pitot heat ON, LVAR DEICE_Pitot_1/_2 ...", flush=True)
    sim.set_lvar("L:DEICE_Pitot_1", 1)
    sim.set_lvar("L:DEICE_Pitot_2", 1)
    time.sleep(2)
    show(sim, "after DEICE_Pitot LVARs = 1")

    print("\nTrying pitot heat ON, standard PITOT_HEAT_SET event ...",
          flush=True)
    sim.send_event("PITOT_HEAT_SET", 1)
    time.sleep(2)
    show(sim, "after PITOT_HEAT_SET = 1")

    print("\nTurning pitot heat back OFF ...", flush=True)
    sim.set_pitot(0)
    time.sleep(2)
    show(sim, "after set_pitot(0)")

    print("\nTrying set altimeter (BAROMETRIC) ...", flush=True)
    sim.set_altimeter()
    time.sleep(2)
    show(sim, "after BAROMETRIC")

    sim.close()
    print("\nDone. Send Arlo this whole output.", flush=True)


if __name__ == "__main__":
    main()
