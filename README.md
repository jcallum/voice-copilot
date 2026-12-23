# Voice Copilot for MSFS

A voice-activated copilot: reads TBM 850 checklists aloud, runs commands
("Gear up") by voice, and speaks pilot-monitoring callouts ("airspeed alive",
"positive rate"). One program, started from `main.py`, with the other files
as modules it imports. Always listening, no push-to-talk, no wake word.
Python, because that's what John knows. Coding starts Dec 7, 2026.

## Dec 19, 2026 — notes from John's Google Doc

John wrote three items in "Notes for Copilot Project" (Google Doc,
Dec 19, 2026) and asked for them to be added. They are in this
version:

1. **"1000 to go to [target altitude]"** — when descending to the
   autopilot's selected altitude, the copilot calls out once,
   1000 ft above it, e.g. "1000 to go to 5000 feet". The target
   is the autopilot altitude lock var (`AUTOPILOT ALTITUDE LOCK
   VAR`); if no altitude is selected, this callout stays silent.
   This is different from the existing "1000 to go", which is
   1000 ft AGL on approach. One assumption to check in the sim:
   John wrote "indicated altitude" — this build reads it as the
   autopilot's selected altitude. If he meant something else,
   say so and it will be changed.
2. **Landing-rate verdict at touchdown** — from the vertical
   speed just before touchdown (the last airborne poll, since
   the watcher only reads the sim twice a second):
   under 100 fpm "That was butter Captain!", 100–200 "Nice
   landing Captain", 200–300 "Good landing Captain", 300–400
   "Good and firm Captain", 400–500 "Pretty firm landing
   Captain", over 500 "We better get maintenance to check the
   gear Captain". It only fires after a real flight (airborne
   above 50 ft), never from a parked start.
3. **Flaps "Speed check"** — if airborne and a flaps command
   comes in, the copilot says "Speed check" first, then the
   safety check decides: full flap is refused above 122 kts
   (Vfe), approach flap above 178 kts (Vfa, newly enforced —
   it was not checked before). If within limits, the flaps
   move. On the ground there is no "Speed check" — it is not
   needed there.

Test it typed and offline first:
```
python test_callouts.py
```
It should end with "PASS", with "1000 to go to 5000 feet" on
the descent and "Nice landing Captain" at touchdown (the
scripted touchdown is at -200 fpm). Then run `python main.py`
and fly it. The flaps speed check needs the real sim to test
— say "flaps landing" airborne at a safe speed and listen for
"Speed check" before the flaps move.

Copy the files in `voice-copilot-notes-dec19.zip` into the
voice-copilot folder, overwriting — `callouts.py`,
`test_callouts.py`, `commands.py`, `main.py`, `sim.py`,
`tbm850.yaml`, `README.md`. Do NOT copy the `checklists/`
folder.

## Gear check fix — Dec 19, 2026

"Gear up" raised the gear in the sim but the copilot said "Gear
did not move". The check demanded the gear read exactly 0%
extended within 8 seconds. `sim.py` now accepts 5% or less as
"up" (and 95% or more as "down"), and `commands.py` prints the
actual gear pct/handle values in the terminal if a gear check
still fails, so the next fix can be based on numbers, not a
guess. Sent as `voice-copilot-gear-fix.zip` (sim.py, commands.py).

## TBM Test 2 fixes — Dec 17, 2026

John flew a test flight and sent six notes (`TBM test flight 2.txt`).
Fixed in `sim.py`, `commands.py`, `checklist.py`, `tbm850.yaml`:

1. **"Gear up" said the gear were already up (they were down).**
   **"Gear down" moved the gear but said it did not move.** Both fit
   `GEAR_TOTAL_PCT_EXTENDED` coming back as 0–1 (a fraction) instead
   of 0–100 (a percent): down reads 1.0, which the old code took as
   "1% extended". `sim.py` now normalises either scale to 0–100 and
   checks the gear handle as well.
2. **Pitot heat on/off not working.** Black Square drives the two
   pitot switches with LVARs, not the standard event — in v1.5,
   `L:var_PitotHeatSwitch_L` / `_R`; in older presets,
   `L:DEICE_Pitot_1` / `_2`. `sim.set_pitot()` now tries both LVAR
   namings for both heaters, then still sends `PITOT_HEAT_SET`.
   If the sim cannot report the pitot state at all, the app now
   takes the command as sent instead of saying it did not move.
   Run `python diag_gear_pitot.py` with MSFS running — it tries
   each pitot method in turn and prints the state after each, so
   we can see which one moves the switches.
3. **Checklists said the item count again.** The spoken start line
   has no count in this folder's `checklist.py` — but the merged
   app only told John to copy `main.py`, so the sim PC was still
   running the older `checklist.py`. **Copy `checklist.py` over
   too** — it is in this fix zip, and the start line is now
   "Starting Landing checklist." with the count only in the
   terminal.
4. **Lights and flaps worked.** No change.
5. **New command: "set altimeter".** Added to `tbm850.yaml` as
   `BAROMETRIC` — the sim's Set Altimeter command, the same as
   pressing B: syncs the altimeter to the local pressure. (The
   "," key John suggested is the gauge-keystroke range, not the
   Set Altimeter binding — B / `BAROMETRIC` is the command.)
   Also hears "altimeter set".

Copy **all** the files in `voice-copilot-test2-fixes.zip` into the
`voice-copilot` folder on the sim PC, overwriting the ones there —
`sim.py`, `commands.py`, `checklist.py`, `tbm850.yaml`,
`diag_gear_pitot.py`, `README.md`. Do NOT copy the `checklists/`
folder (your edited checklist files would be overwritten). Then
run `python main.py` and test again tomorrow, as John planned.

## Phase 3 — monitoring callouts (Dec 18, 2026)

The copilot now watches the sim and speaks pilot-monitoring
callouts, through the same speaker as everything else. It only
speaks — it never sends anything to the sim and never acts on a
callout by itself. After "positive rate" it asks "gear up?" and
waits: say "gear up" as a normal command. The watcher never
raises the gear itself.

Takeoff, each once per takeoff (thresholds from `tbm850.yaml`):
- "airspeed alive" — 40 kt on the ground roll
- "rotate" — Vr, 85 kt
- "V2" — 110 kt
- "positive rate" — airborne, vertical speed above 100 fpm
- "gear up?" — once, right after "positive rate"

Landing, each once per approach, while descending:
- "1000 to go", "500", "minimums" (200 ft), "100"
- "sink rate" — if vertical speed is below -1000 fpm while
  below 1000 ft AGL, at most once every 10 seconds

There is no "V1" callout — it is not in the profile. The
gear-not-down warning in the yaml is still a TODO, not built.

Callouts hold while a checklist is running, instead of talking
over it, and speak when the checklist finishes. They reset for
the next takeoff (a new ground roll) and the next approach
(climbing back above 1500 ft, or after touchdown). No sim, no
callouts — checklists still work on their own.

1. Test it first, typed and offline (no mic, no sim needed):
   ```
   python test_callouts.py
   ```
   It runs a scripted takeoff and approach and prints the
   callouts in order. It should end with "PASS".
2. Then run the real app, as before:
   ```
   python main.py
   ```
   Fly a takeoff and an approach and listen. Say "copilot stop"
   to finish.
3. When you are done, push the changes:
   ```
   git add .
   git commit -m "Phase 3: monitoring callouts"
   git push
   ```

Copy the files in `voice-copilot-phase3.zip` into the
voice-copilot folder, overwriting — `callouts.py`,
`test_callouts.py`, `main.py`, `sim.py`, `README.md`. Do NOT
copy a `checklists/` folder (there is not one in this zip).

## First session (Dec 7, on the programming PC)

1. Create the GitHub repo (needs John's GitHub account).
2. Copy this folder in, then push it. The repo holds the code,
   `tbm850.yaml`, and the `checklists/` text files.
3. On the sim PC, clone the repo once, then pull before each session.
   No GitHub releases — just clone the source and run it.
4. On the sim PC only: `pip install -r requirements.txt`, then download
   the small Vosk model (~50 MB) there. The model is not in the repo.

## Not in the repo

- The Black Square TBM 850 manual (`BKSQ_TBM850Manual.pdf`) — already in
  Google Drive. The checklist source PDF is also left out; the app reads
  the plain-text files in `checklists/` instead.

## The merged app — commands + checklists in one (Dec 16, 2026)

`main.py` is now the one app. One terminal, one mic. Say a sim
command ("gear up", "flaps landing", lights, pitot heat) or a
checklist name ("checklist before takeoff"), and it does the right
thing. During a checklist, only checklist replies count — a sim
command said mid-checklist is printed and ignored, not run.
"Copilot stop" stops the whole app, from either state.

MSFS is optional at startup: checklists work without it. If a sim
command is said with no sim connection, the app says "Simulator
is not connected" and does nothing in the sim.

1. In the voice-copilot folder, pull the latest code first:
   ```
   git pull
   ```
2. Test the merged app by typing first (no mic, no sim needed):
   ```
   python test_merged.py
   ```
   Type `gear up` — it should say "Simulator is not connected."
   Type `checklist before takeoff` — answer each item with the
   response (e.g. `set`, `auto`, `on`), or `checked`, `repeat`,
   `skip`, or `stop checklist`. Type `copilot stop` to finish.
3. Then run the real app:
   ```
   python main.py
   ```
   Say a command or a checklist name. Say "copilot stop" to finish.
4. When you are done on this PC, push the changes so the other PC
   can pull them:
   ```
   git add .
   git commit -m "Merge commands and checklists into one app"
   git push
   ```

## Phase 2 — commands in the sim (kept working in the merged app)

The command path is unchanged: safety checks first (no gear up on
the ground, no full flap above 122 kts, no gear down above 178 kts),
then the event is sent and the sim state is checked before the
read-back is spoken. Test the commands by typing first, with MSFS
running (no mic needed, safest way to check "gear up" is refused
on the ground):
```
python test_phase2.py
```
Type `flaps takeoff`, `landing lights on`, `gear up` (should be
refused on the ground), then `stop` to finish.

Two things to check in the sim, and tell Arlo:
- "flaps takeoff" — does the flap lever land on the middle detent?
  The code maps it to FLAPS_SET 8192 (halfway); if it lands wrong,
  that number needs adjusting.
- "taxi lights on" / "nav lights on" — do those lights come on?
  Those two events are sent a different way from the rest (see
  sim.py), so they need confirming in the sim.
- Pitot heat (Dec 15): the event sets the sim state, but the
  cockpit switch does not visibly move — likely an LVAR in the
  Black Square model, like the yaw damper. Known issue, not fixed.

## Phase 4 — checklists by voice (brought forward, Dec 15, 2026)

John said Dec 15 "We'll get to Phase 3 tomorrow. Maybe checklist?" —
so checklists came next, ahead of the monitoring callouts (Phase 3).
No sim connection: checklists are read aloud only, the app never
acts on a checklist item by itself.

1. Test by typing first (no mic needed, no sim needed):
   ```
   python test_checklist.py
   ```
   Type a number to pick a checklist. It speaks each item —
   challenge only, e.g. "Flight controls". Type the response
   (e.g. `set`, `auto`, `on`), or `checked` (also `check` or
   `next`), `repeat`, `skip`, or `stop`. When it finishes it
   says e.g. "Before Takeoff checklist complete" and shows the
   list again. Type `stop` at the list to finish.
2. Then run the voice version — now the merged `main.py`
   (see above). The standalone `main_checklist.py` is kept in
   the folder for reference, but you do not need a second
   terminal any more.
3. When you are done on this PC, push the changes so the other PC
   can pull them:
   ```
   git add .
   git commit -m "Phase 4: checklists by voice"
   git push
   ```

The checklist files are plain text in `checklists/` — one line per
item, `Item: Response`, lines starting with `#` are comments. Edit
them in any text editor; no code changes needed. The app reads the
file list from `tbm850.yaml` under "checklists:".

Voice phrases that may be hard for Vosk to hear — worth knowing:
- "check" and "checked" sound alike. That is harmless here: both
  mean the same thing (item done, next one).
- "before takeoff" and "after takeoff" (same for start and landing)
  differ by one word. Say "before" / "after" clearly; if it starts
  the wrong checklist, say "stop checklist" and start again.
- "stop checklist" ends the checklist; "copilot stop" quits the
  whole app. They sound different enough, but say the full phrase.
- Say the full start phrase ("checklist before takeoff") — just
  saying "checklist" on its own does nothing.

## Files

- `tbm850.yaml` — the TBM 850 profile: speeds, commands, callout
  thresholds, checklist paths. Single source of truth.
- `checklists/` — 8 plain-text checklists, 57 items, from John's PDF.
- `notebook.md` — decisions, phases, libraries, app structure.
- `spike.py` — Phase 0 test: proves Python can talk to MSFS. Run it on the sim PC with MSFS running: `python spike.py`.
- `speaker.py` — Phase 1: speaks lines one at a time from a queue, with a fresh speech engine per line (the Dec 15 fix for pyttsx3 going silent after the first line). Test on its own: `python speaker.py`.
- `listener.py` — Phase 1: always listening on the mic with Vosk, fixed grammar from `tbm850.yaml` only, confidence 0.7 or better. Needs the Vosk small English model unzipped in this folder (see the file). Test on its own: `python listener.py`. Since Phase 4 it also takes an optional `extra_phrases=` list (used by `main_checklist.py` for the checklist phrases); `main.py` passes nothing, so Phase 2 behaviour is unchanged.
- `test_phase1.py` — Phase 1 test: speak a command, hear the read-back. No sim needed, nothing sent to MSFS yet. Run: `python test_phase1.py`.
- `sim.py` — Phase 2: the SimConnect link. Reads gear, flaps, speed, height, vertical speed and lights; sends the events from `tbm850.yaml`. Test on its own: `python sim.py` (prints the current state).
- `commands.py` — Phase 2: the fixed command table from `tbm850.yaml`. Safety checks first (no gear up on the ground, no full flap above 122 kts, no gear down above 178 kts), then sends the event and checks the sim actually did it before speaking the read-back.
- `main.py` — the merged app (Dec 16, 2026): one Listener, one Speaker, one SimLink. Listens, runs commands in the sim and checklists aloud, speaks the result. Say "copilot stop" to finish. Starts without MSFS; sim commands then say "Simulator is not connected." Since Dec 18 it also starts the Phase 3 callout watcher when the sim is connected.
- `callouts.py` — Phase 3 (Dec 18, 2026): watches the sim twice a second and speaks monitoring callouts — "airspeed alive", "rotate", "V2", "positive rate", "gear up?", then "1000 to go", "500", "minimums", "100" and "sink rate" on approach. Informational only; it never sends anything to the sim. Thresholds come from `tbm850.yaml`, not from the code. Test on its own: `python callouts.py` (prints the thresholds).
- `test_callouts.py` — Phase 3 test: a scripted takeoff and approach with fake sim states, no mic, no sim. Run: `python test_callouts.py`. It should end with "PASS".
- `test_merged.py` — merged test: type a command and a checklist name, no mic, no sim. Run: `python test_merged.py`.
- `test_phase2.py` — Phase 2 test: type a command phrase instead of saying it, so you can check the sim link and the safety checks without the mic. Run: `python test_phase2.py`.
- `checklist.py` — Phase 4: loads a checklist text file and runs it — speaks the challenge only (e.g. "Auxiliary fuel pump"), waits for the expected response (e.g. "auto") or "checked" (also "check" or "next"), "repeat" speaks it again, "skip" moves on, "stop checklist" ends early, and at the end it says e.g. "Landing checklist complete". No sim connection. Test on its own: `python checklist.py` (lists all 8 checklists with item counts).
- `test_checklist.py` — Phase 4 test: pick a checklist by number and type checked / repeat / skip / stop. No mic, no sim. Run: `python test_checklist.py`.
- `main_checklist.py` — Phase 4: checklists by voice, standalone. Kept for reference; the merged `main.py` does this now, so you do not need a second terminal. Say "start before takeoff checklist" or "checklist before takeoff", then the response, "checked", "repeat", "skip" or "stop checklist" after each item. Say "copilot stop" to finish. Run: `python main_checklist.py`.
- `first-session-cheat-sheet.md` — the Dec 7 commands, copy-and-paste.
- Full plan: `voice-copilot-app-plan/voice-copilot-app-plan.pdf`
