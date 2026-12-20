# My Jarves AI

A personal "JARVIS" assistant for your Windows PC, powered by Claude.

**Stage 1 (this version):** chat with Jarvis by typing. It can:

- tell the time and date
- check your PC's health (CPU, memory, disk, battery, busiest programs)
- give the weather and a 3-day forecast (Open-Meteo, free)
- open apps, folders and websites ("open Chrome", "open my downloads", "open YouTube")
- search the web for news and facts
- write reports and save them as files in `reports/`
- remember things about you between sessions (`data/memory.json`)

Coming next: stage 2 voice (speak and listen), stage 3 "Hey Jarvis" wake word, stage 4 a glowing desktop HUD.

## Setup on Windows

1. Install **Python 3.11 or newer** from [python.org](https://www.python.org/downloads/). Tick **"Add python.exe to PATH"** in the installer.
2. Get the code into your folder. In a terminal:
   ```bat
   cd "C:\Users\Lenovo\personal project"
   git clone https://github.com/dongjrperez-netizen/My-Jarves-AI.git "Jarves Ai"
   cd "Jarves Ai"
   ```
   (If the `Jarves Ai` folder already exists and is empty, delete it first, or run `git clone ... .` from inside it.)
3. Double-click **`setup.bat`**. It creates a private Python environment, installs everything, and makes your `.env` settings file.
4. Connect Jarvis to Claude, using one of these:
   - **Recommended:** run `ant auth login` and sign in to the Claude Console in your browser (this is a separate account from claude.ai, with its own billing).
   - **Or** create an API key in the Claude Console (console.anthropic.com, under API keys) and paste it after `ANTHROPIC_API_KEY=` in `.env`.

   Add a little credit in the Console ($5 is plenty to start). Never paste your key into a chat or commit `.env`.
5. Open `.env` and set your name and home city.
6. Double-click **`run.bat`** to start Jarvis.

## Things to try

```
You › What's the time?
You › How is my PC doing?
You › What's the weather tomorrow?
You › Open Spotify
You › My favourite drink is black coffee, remember that
You › Give me a daily report: time, weather, PC health and today's top tech news
You › /new      (start a fresh conversation)
You › /exit
```

## How it works

```
You type → Claude (brain, claude-opus-5-5) → answers, or calls a tool
                                   ↓
          tools run on your PC (jarvis/tools/) → results go back to Claude
                                   ↓
                         Claude writes the reply
```

- `jarvis/brain.py` — talks to Claude with the SDK's tool runner. Everyday chat uses low effort for speed; messages about reports, summaries or research use medium effort. The instructions are cached to cut cost. If Claude declines a request for safety reasons, the API retries it on a fallback model.
- `jarvis/tools/` — the "hands": one file per skill. Add an app to `WINDOWS_APPS` in `apps.py` to teach Jarvis to open it.
- `jarvis/main.py` — the terminal chat screen.

## Cost

Claude Opus 5.5 costs about $4 per million input tokens and $20 per million output tokens. A normal question costs well under one US cent; a long report with web searches costs a few cents. Web search adds a small fee per search; turn it off with `JARVIS_WEB_SEARCH=off` in `.env`.

## Developer notes

```bat
pip install -r requirements-dev.txt
python -m pytest
```

The tests use a fake Claude API, so they need no key or credit.
