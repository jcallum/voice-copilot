# Voice Copilot — Project Notebook

A voice-activated copilot for flight simulation. Start the app before entering VR, then everything is by voice.

## The idea

- Reads checklists aloud (challenge-and-response).
- Performs tasks on voice command: gear, flaps, lights ("Gear up").
- Monitors the aircraft and speaks pilot-monitoring callouts: "airspeed alive", V-speeds, "rotate", "positive rate", altitude callouts, "sink rate".
- Started on the desktop before VR; no touching anything once the headset is on.

## Plan document

Full 8-page plan: `voice-copilot-app-plan/voice-copilot-app-plan.pdf` (in this goal's files).

## Decisions made (Nov 28, 2026)

- **First aircraft:** Black Square TBM 850 (a plane John likes to fly).
- **Language:** Python (John knows some Python, not C#). Sim link via python-simconnect.
- **Listening:** Always listening — no push-to-talk (PTT is for VATSIM/BATC), no wake word. Fixed command grammar keeps stray speech from triggering commands.
- **Build, don't buy:** John has some FS2Crew mods but wants something more customized.
- **Setup:** Two Windows PCs on the home network — one for the simulator, one for programming. VS Code and GitHub. Code on the programming PC, app runs on the sim PC.
- **Aircraft profiles:** One config file per aircraft (e.g. `tbm850.yaml`), read at startup — V-speeds, flap settings, callout thresholds, command mappings, checklist files. Checklists are separate plain text files, editable without touching code.
- **Safety:** Always read back, verify don't assume, confirm irreversible actions, never fight manual input. Callouts are informational only — the app never acts on a callout by itself (after "positive rate" it prompts "gear up?" and waits for John's command). "Copilot, stop" kill phrase.
- **AI (v2):** Natural phrasing, questions from live sim data, smarter callouts. Rule: the AI only picks from the fixed, tested command list — it never invents a command.

## Build phases

- **Phase 0** — Project setup: GitHub repo, code onto the sim PC, confirm python-simconnect talks to MSFS there. Spike script sketched Nov 30, 2026 (`spike.py` in this folder): connects to MSFS, prints the exact aircraft title (answers the Phase 0 title-string question), and speaks gear/flap changes out loud as John moves the levers, with airspeed printed to prove live numbers flow. Variable names verified against the Python-SimConnect library itself (GEAR_TOTAL_PCT_EXTENDED, GEAR_HANDLE_POSITION, FLAPS_HANDLE_INDEX, AIRSPEED_INDICATED, TITLE). Run on the sim PC with MSFS running and the TBM 850 loaded: `python spike.py`, Ctrl+C to stop. Install: `pip install -r requirements.txt` on the sim PC. The SimConnect package name on PyPI is just `SimConnect` — `pip install Python-SimConnect` fails (no such package), so that is what requirements.txt uses; verified by a dry run Nov 30, 2026 (resolves SimConnect 0.4.26, pyttsx3, vosk). Moving code: write in VS Code on the programming PC, commit and push to GitHub; on the sim PC, clone the repo once, then pull before each session. No GitHub releases — releases are for distributing packaged software to other people, and here the only user is John on his own two PCs; he runs the app from the Python source directly. (Packaging with PyInstaller is a later polish item, not v1.) The repo holds code, the aircraft profile (tbm850.yaml) and the checklist text files. It does not hold the manual PDF (already in John's Google Drive) or the Vosk speech model (~50 MB — download it on the sim PC instead).
- **Phase 1** — Voice in/out (fixed grammar, read-backs).
- **Phase 2** — First profile: TBM 850 commands (gear, flaps, lights).
- **Phase 3** — Monitoring callouts (phase-aware, informational only).
- **Phase 4** — Checklists.
- **Phase 5** — VR test.
- **Phase 6** — AI layer (v2).

## Checklist source

- `TBM_Checklist.pdf` — John's TBM 850 checklist, saved here Nov 29, 2026. Covers: Before Start, After Start, Before Takeoff, After Takeoff, Descent, Landing, After Landing, Securing. This is the source for the app's TBM 850 checklist files (Phase 4).
- `checklists/` — the PDF converted to plain text files Nov 29, 2026, one file per phase (before_start, after_start, before_takeoff, after_takeoff, descent, landing, after_landing, securing), 57 items total, each line `Item: Response`. These are the files the app will read. Edit them in any text editor to change a checklist.
- `tbm850.yaml` — the TBM 850 aircraft profile, started Nov 29, 2026. Speeds (from AOPA/Eurocontrol POH data), flap positions, checklist file paths, 15 voice commands with SimConnect events and read-backs, monitoring callout thresholds, and listening settings (no PTT, no wake word). Still to confirm in the sim (Phase 0): exact MSFS aircraft title string, rotation speed (Vr, listed as 85), flap handle indices, and the yaw damper variable (likely an LVAR, commented out for now).
- `BKSQ_TBM850Manual.pdf` — the Black Square TBM 850 User Guide (2023), 105 pages, downloaded from John's Google Drive Nov 29, 2026. Used to correct the config: Vr confirmed 85; Vs 81 / Vso 65 (not the AOPA figures); Vfe is 122 for full flap (178 is Vfa, approach flap); added Vg 120, Vis 200, Vne 266. The manual does not name the yaw damper LVAR, so that stays a Phase 0 sim check.

## Libraries verified (Nov 29, 2026)

Checked before coding starts, so Phase 0 has no surprises:
- **SimConnect:** classic Python-SimConnect (odwdinc) — wraps SimConnect.dll, reads SimVars, triggers events; used by MSFS 2024 projects. Alternatives if it gives trouble: pysimconnect (newer, has a CLI and a mock mode for testing without the sim) and simconnect-H (zero pip dependencies, PyInstaller-friendly). All need SimConnect.dll and MSFS running on the same machine — which is why the app runs on the sim PC.
- **Voice recognition:** Vosk first choice — offline, streaming, CPU-friendly, small model (~50 MB), and it can constrain its vocabulary to our fixed command phrases at runtime, which is exactly what always-listening with no wake word needs. faster-whisper as fallback.
- **Speech:** pyttsx3, using Windows' built-in voices, offline.

## App structure (sketched Nov 29, 2026)

The plan has the basic loop (listen → match → send → verify → read back), but the code structure — which files do what — was only sketched on Nov 29. One small Python program, split into modules: separate files that the main program imports, each holding the functions for one job, so each part can be tested on its own. They are not separate programs — there is one program, started from `main.py`, and the work inside each module is done by functions (with a small class only where something needs to keep state, e.g. the SimConnect connection or the current checklist position). The profile file (`tbm850.yaml`) is the single source of truth — no aircraft numbers hard-coded in code.

- `main.py` — starts everything, loads the profile, runs the main loop.
- `config.py` — reads `tbm850.yaml` (speeds, commands, thresholds, checklist paths).
- `sim.py` — the SimConnect link. Connects to MSFS, keeps a shared copy of the aircraft state (airspeed, vertical speed, altitude, gear, flaps, lights), sends commands, and checks a command actually worked.
- `listener.py` — microphone + Vosk. Always listening, fixed grammar only; passes on exact, high-confidence phrases and ignores everything else.
- `speaker.py` — pyttsx3 voice. One queue, so read-backs, checklist items and callouts never talk over each other.
- `commands.py` — the fixed command table: phrase → SimConnect event + read-back + safety check (e.g. refuse gear up on the ground). This is the same list the v2 AI picks from.
- `callouts.py` — the watcher. Reads the shared aircraft state, works out the phase (ground, takeoff roll, climb, cruise, descent, approach), fires callouts at the thresholds. Informational only.
- `checklists.py` — the checklist engine. Reads the plain-text files, reads items aloud, waits for "Checked", handles repeat / hold / stop.

How they fit together: mic → Vosk (fixed grammar) → phrase → commands → sim sends the event → sim verifies the state changed → speaker reads back. Meanwhile the sim keeps the shared state fresh → callouts watch it and speak at the right moments. Checklists run through the same path. Three threads: main loop (sim + callouts), listener (mic + Vosk), speaker queue. One voice at a time; manual input always wins.

## Timing

Coding starts after John is home — Dec 7, 2026 (back from Mexico).

## GitHub-ready files (added Nov 29, 2026)

- `README.md` — what the app is and the first-session steps for Dec 7.
- `requirements.txt` — Python-SimConnect, vosk, pyttsx3, PyYAML.
- `.gitignore` — keeps the manual PDF, the checklist source PDF, the Vosk model, venv and cache files out of the repo.
- Still a first-session job on Dec 7: creating the GitHub repo itself, which needs John's GitHub account.

## Open items

- None outstanding for v1 — all decisions made Nov 28, 2026.
- V2 model choice (online vs local) and cost — a v2 decision, doesn't affect v1.

## Notes

- Add notes, ideas, and test results here as the project goes.
