# My Jarves AI

A personal "JARVIS" assistant for your Windows PC, powered by Claude.

**Talk to Jarvis out loud, or type.** It listens through your microphone, answers in a natural British voice, and can:

- tell the time and date
- check your PC's health (CPU, memory, disk, battery, busiest programs)
- give the weather and a 3-day forecast (Open-Meteo, free)
- open apps, folders and websites ("open Chrome", "open my downloads", "open YouTube")
- search the web for news and facts
- write reports and save them as files in `reports/`
- remember things about you between sessions (`data/memory.json`)

Done so far: stage 1 (text chat and tools) and stage 2 (voice). Coming next: stage 3 "Hey Jarvis" wake word, stage 4 a glowing desktop HUD.

## Setup on Windows

**Already set up stage 1?** In your `Jarves Ai` folder run `git pull`, then double-click `setup.bat` again to install the voice packages.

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
6. Double-click **`run.bat`** to start Jarvis. The first start downloads the speech recognition model (about 150 MB), so give it a minute.

### Talking to Jarvis

- Press **Enter**, then speak. Jarvis stops listening when you pause for about a second.
- Or just type a message and press Enter.
- Press **Ctrl+C** while Jarvis is talking to cut it off.
- `/mute` and `/unmute` turn the spoken replies off and on. Say or type "goodbye Jarvis" to quit.
- `run-text.bat` starts Jarvis in type-only mode (no microphone or voice).

The voice comes from Microsoft's free online voices (edge-tts). Without internet, Jarvis switches to the built-in Windows voice. Speech recognition (faster-whisper) runs on your own PC, so what you say is turned into text locally; the text is then sent to Claude.

Change the voice or the recognition settings in `.env`:

| Setting | What it does |
|---|---|
| `JARVIS_TTS_VOICE` | The speaking voice, e.g. `en-GB-RyanNeural` (default), `en-US-GuyNeural`, `en-PH-JamesNeural` |
| `JARVIS_TTS_RATE` | Speaking speed, e.g. `+10%` or `-5%` |
| `JARVIS_WHISPER_MODEL` | `tiny` (fastest), `base` (default), `small` (more accurate, slower) |
| `JARVIS_WHISPER_LANGUAGE` | `en` if you only speak English; empty to detect the language |
| `JARVIS_VOICE` | `off` to always start in type-only mode |

If Jarvis says "Voice is off" at start, check that a microphone is plugged in and allowed in Windows Settings → Privacy & security → Microphone ("Let desktop apps access your microphone").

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
You speak → faster-whisper (on your PC) → text
You type ─────────────────────────────────┐
                                          ↓
                                       Claude (brain, claude-opus-5-5) → answers, or calls a tool
                                   ↓
          tools run on your PC (jarvis/tools/) → results go back to Claude
                                   ↓
                         Claude writes the reply → printed, and spoken by edge-tts
```

- `jarvis/brain.py` — talks to Claude with the SDK's tool runner. Everyday chat uses low effort for speed; messages about reports, summaries or research use medium effort. The instructions are cached to cut cost. If Claude declines a request for safety reasons, the API retries it on a fallback model.
- `jarvis/tools/` — the "hands": one file per skill. Add an app to `WINDOWS_APPS` in `apps.py` to teach Jarvis to open it.
- `jarvis/voice/ears.py` — records from the mic until you stop talking, then turns it into text.
- `jarvis/voice/mouth.py` — cleans the reply for speech and says it out loud.
- `jarvis/main.py` — the terminal chat screen.

## Cost

Claude Opus 5.5 costs about $4 per million input tokens and $20 per million output tokens. A normal question costs well under one US cent; a long report with web searches costs a few cents. Web search adds a small fee per search; turn it off with `JARVIS_WEB_SEARCH=off` in `.env`.

## Developer notes

```bat
pip install -r requirements-dev.txt
python -m pytest
```

The tests use a fake Claude API and synthetic audio, so they need no key, credit or microphone.
