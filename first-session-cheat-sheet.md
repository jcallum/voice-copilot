# First session cheat sheet — Dec 7, 2026

For the voice copilot project. You only need three commands — copy and
paste them one at a time. Do this on the sim PC unless a step says
programming PC.

## Before you start

- MSFS running, with a flight loaded in the TBM 850 (needed for the
  spike test at the end).
- You need your GitHub account for step 1.

## 1. Programming PC — create the repo and push the code

In VS Code, open the project folder, then in the terminal:

```
git init
git add .
git commit -m "Voice copilot — first version"
```

Then create a new empty repo on github.com (in your browser), and
follow the "push an existing repository" lines GitHub shows you.
They look like this — replace `YOUR-NAME` with your GitHub username:

```
git remote add origin https://github.com/YOUR-NAME/voice-copilot.git
git push -u origin main
```

## 2. Sim PC — get the code

In a terminal on the sim PC:

```
git clone https://github.com/YOUR-NAME/voice-copilot.git
cd voice-copilot
```

Before each later session, run this in the same folder to get the
latest code from the programming PC:

```
git pull
```

## 3. Sim PC — install the libraries (once only)

In the same folder:

```
pip install -r requirements.txt
```

Note: do NOT type `pip install Python-SimConnect` — that package
does not exist. The file already has the right name, `SimConnect`.

## 4. Sim PC — run the spike test

With MSFS still running and the TBM 850 loaded:

```
python spike.py
```

What should happen: it says the aircraft name out loud, then speaks
"gear down / gear up" and the flap position each time you move the
levers in the sim. Airspeed prints on screen. Press Ctrl+C to stop.

- If it says "Could not connect to the simulator": check MSFS is
  running with a flight loaded (not just on the menu), then run it
  again.
- If it works, Phase 0 passes — the sim link is proven and we build
  the real app on top of it.

## The three commands to remember

```
git clone https://github.com/YOUR-NAME/voice-copilot.git   (sim PC, once)
pip install -r requirements.txt                            (sim PC, once)
python spike.py                                             (sim PC, to test)
```
