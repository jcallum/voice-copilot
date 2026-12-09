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

## Files

- `tbm850.yaml` — the TBM 850 profile: speeds, commands, callout
  thresholds, checklist paths. Single source of truth.
- `checklists/` — 8 plain-text checklists, 57 items, from John's PDF.
- `notebook.md` — decisions, phases, libraries, app structure.
- `spike.py` — Phase 0 test: proves Python can talk to MSFS. Run it on the sim PC with MSFS running: `python spike.py`.
- `first-session-cheat-sheet.md` — the Dec 7 commands, copy-and-paste.
- Full plan: `voice-copilot-app-plan/voice-copilot-app-plan.pdf`
