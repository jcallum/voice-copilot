# Voice Copilot for MSFS

A voice-activated copilot: reads TBM 850 checklists aloud, runs commands
("Gear up") by voice, and speaks pilot-monitoring callouts ("airspeed alive",
"positive rate"). One program, started from `main.py`, with the other files
as modules it imports. Always listening, no push-to-talk, no wake word.
Python, because that's what John knows. Coding starts Dec 7, 2026.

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

## Phase 2 — run the real app (on the sim PC)

1. Start MSFS, load a flight in the TBM 850.
2. In the voice-copilot folder, pull the latest code first:
   ```
   git pull
   ```
3. Test the commands by typing first (no mic needed, safest way to
   check "gear up" is refused on the ground):
   ```
   python test_phase2.py
   ```
   Type `flaps takeoff`, `landing lights on`, `gear up` (should be
   refused on the ground), then `stop` to finish.
4. Then run the real app:
   ```
   python main.py
   ```
   Say a command, e.g. "gear up" or "flaps landing". The app sends
   it to the sim, checks the sim did it, and speaks the read-back.
   Say "copilot stop" to finish.
5. When you are done on this PC, push the changes so the other PC
   can pull them:
   ```
   git add .
   git commit -m "Phase 2: commands in the sim"
   git push
   ```

Two things to check in the sim on the first run, and tell Arlo:
- "flaps takeoff" — does the flap lever land on the middle detent?
  The code maps it to FLAPS_SET 8192 (halfway); if it lands wrong,
  that number needs adjusting.
- "taxi lights on" / "nav lights on" — do those lights come on?
  Those two events are sent a different way from the rest (see
  sim.py), so they need confirming in the sim.

## Files

- `tbm850.yaml` — the TBM 850 profile: speeds, commands, callout
  thresholds, checklist paths. Single source of truth.
- `checklists/` — 8 plain-text checklists, 57 items, from John's PDF.
- `notebook.md` — decisions, phases, libraries, app structure.
- `spike.py` — Phase 0 test: proves Python can talk to MSFS. Run it on the sim PC with MSFS running: `python spike.py`.
- `speaker.py` — Phase 1: speaks lines one at a time from a queue, with a fresh speech engine per line (the Dec 15 fix for pyttsx3 going silent after the first line). Test on its own: `python speaker.py`.
- `listener.py` — Phase 1: always listening on the mic with Vosk, fixed grammar from `tbm850.yaml` only, confidence 0.7 or better. Needs the Vosk small English model unzipped in this folder (see the file). Test on its own: `python listener.py`.
- `test_phase1.py` — Phase 1 test: speak a command, hear the read-back. No sim needed, nothing sent to MSFS yet. Run: `python test_phase1.py`.
- `sim.py` — Phase 2: the SimConnect link. Reads gear, flaps, speed, height and lights; sends the events from `tbm850.yaml`. Test on its own: `python sim.py` (prints the current state).
- `commands.py` — Phase 2: the fixed command table from `tbm850.yaml`. Safety checks first (no gear up on the ground, no full flap above 122 kts, no gear down above 178 kts), then sends the event and checks the sim actually did it before speaking the read-back.
- `main.py` — Phase 2: the real app. Listens, runs commands in the sim, speaks the result. Say "copilot stop" to finish.
- `test_phase2.py` — Phase 2 test: type a command phrase instead of saying it, so you can check the sim link and the safety checks without the mic. Run: `python test_phase2.py`.
- `first-session-cheat-sheet.md` — the Dec 7 commands, copy-and-paste.
- Full plan: `voice-copilot-app-plan/voice-copilot-app-plan.pdf`
