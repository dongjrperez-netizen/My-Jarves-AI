# My Jarves AI

A personal "JARVIS" assistant for your Windows PC, powered by a free local AI (Ollama) or by Claude.

**Say "Hey Jarvis" and talk.** Jarvis waits for its name, listens through your microphone, answers in a natural British voice, and can:

- tell the time and date
- check your PC's health (CPU, memory, disk, battery, busiest programs)
- give the weather and a 3-day forecast (Open-Meteo, free)
- open apps, folders and websites ("open Chrome", "open my downloads", "open YouTube")
- search the web for news and facts
- write reports and save them as files in `reports/`
- remember things about you between sessions (`data/memory.json`)

![The JARVIS HUD](docs/hud.png)

All four stages are done: text chat and tools, voice, the "Hey Jarvis" wake word, and the glowing desktop HUD above.

## Setup on Windows

**Already set up an earlier stage?** In your `Jarves Ai` folder run `git pull`, then double-click `setup.bat` again to install the new packages.

1. Install **Python 3.11 or newer** from [python.org](https://www.python.org/downloads/). Tick **"Add python.exe to PATH"** in the installer.
2. Get the code into your folder. In a terminal:
   ```bat
   cd "C:\Users\Lenovo\personal project"
   git clone https://github.com/dongjrperez-netizen/My-Jarves-AI.git "Jarves Ai"
   cd "Jarves Ai"
   ```
   (If the `Jarves Ai` folder already exists and is empty, delete it first, or run `git clone ... .` from inside it.)
3. Double-click **`setup.bat`**. It creates a private Python environment, installs everything, and makes your `.env` settings file.
4. Pick Jarvis's brain (set `JARVIS_BRAIN` in `.env`):

   **Ollama (default, free):** everything runs on your PC, with no account or credit.
   1. Install Ollama from [ollama.com/download](https://ollama.com/download) and open it once.
   2. In a terminal run `ollama pull qwen2.5:7b` (about 4.7 GB; it needs about 8 GB of RAM). On a weaker PC use `ollama pull llama3.2:3b` and set `JARVIS_OLLAMA_MODEL=llama3.2:3b` in `.env`.

   Ollama answers are simpler than Claude's, it can't search the web, and speed depends on your PC.

   **Claude (smarter, paid):** set `JARVIS_BRAIN=claude`, then connect Jarvis to the Claude API using one of these. A claude.ai Pro or Max plan doesn't cover the API: it is billed separately in the Claude Console.
   - **Recommended:** run `ant auth login` and sign in to the Claude Console in your browser (this is a separate account from claude.ai, with its own billing).
   - **Or** create an API key in the Claude Console (console.anthropic.com, under API keys) and paste it after `ANTHROPIC_API_KEY=` in `.env`.

   Add a little credit in the Console ($5 is plenty to start). Never paste your key into a chat or commit `.env`.
5. Open `.env` and set your name and home city.
6. Double-click **`run.bat`** to open the Jarvis HUD. The first start downloads the speech recognition model (about 150 MB) and the wake word model (a few MB), so give it a minute.

### The HUD

`run.bat` opens the desktop HUD:

- **Centre:** the arc reactor. It glows cyan when standing by, green when listening, amber while thinking or using a tool, and pulses blue while speaking. The line under it says what Jarvis is doing ("Scanning your PC", "Searching the web"…).
- **Left:** live CPU, memory, disk and battery, plus uptime.
- **Right:** the conversation.
- **Bottom:** type and press Enter, or click **TALK** to speak without the wake word. 🔊 mutes the voice, and **STOP** (or the Esc key) cuts Jarvis off mid-sentence.

Say "Hey Jarvis" at any time while the HUD is open. If something goes wrong with no window showing, check `data/jarvis.log`.

Prefer the terminal? `run-terminal.bat` starts the text-and-voice terminal version, and `run-text.bat` the type-only version.

### Talking to Jarvis

**Hands-free (default):** say **"Hey Jarvis"** or **clap twice**. You hear a rising chime, then ask your question. Jarvis answers, then keeps listening for about 6 seconds so you can ask a follow-up without saying "Hey Jarvis" again. A falling chime means it went back to waiting. Say "thank you Jarvis" or "go to sleep" to end a conversation early.

**Typing mode (terminal version):** press **Ctrl+C** while Jarvis is waiting. Then press **Enter** and speak, or type a message. Type `/wake` to go back to hands-free.

- Jarvis stops listening when you pause for about a second.
- Press **Ctrl+C** while Jarvis is talking to cut it off.
- `/mute` and `/unmute` turn the spoken replies off and on. `/new` starts a fresh conversation. Say or type "goodbye Jarvis" to quit.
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
| `JARVIS_WAKE_WORD` | `off` to start in typing mode (press Enter to speak) |
| `JARVIS_WAKE_THRESHOLD` | How sure Jarvis must be it heard its name: `0.3` wakes more easily, `0.6` gives fewer false wakes (default `0.4`) |
| `JARVIS_CLAP` | `double` (default) wakes Jarvis on two quick claps, `single` on one clap, `off` turns clapping off |
| `JARVIS_CLAP_LEVEL` | How loud a clap must be: lower is more sensitive, `0.4` only reacts to loud claps (default `0.15`) |
| `JARVIS_MIC_GAIN` | Boosts a quiet mic for the wake word and claps (`1.0` = as is; `mic-test.bat` sets it) |
| `JARVIS_FOLLOW_UP_SECONDS` | How long Jarvis waits for a follow-up without the wake word (`0` = always say "Hey Jarvis") |

Clap twice, about a third of a second apart, like a quick "clap-clap". Talking, music and long noises are ignored; a door slam or a knock can occasionally count as a clap.

### If "Hey Jarvis" or clapping is hard to trigger

Run **`mic-test.bat`** (close Jarvis first). It asks you to stay quiet, say "Hey Jarvis" three times and clap three times, then measures your mic and offers to save the best `JARVIS_MIC_GAIN`, `JARVIS_WAKE_THRESHOLD` and `JARVIS_CLAP_LEVEL` to `.env`. Reopen Jarvis afterwards.

It isn't about how fast your PC is: the wake word and clap detector are tiny. It is almost always the microphone:

- **Quiet laptop mic:** built-in mic arrays are often quiet. `JARVIS_MIC_GAIN` boosts them (the mic test picks the value). You can also raise the level in Windows Settings → System → Sound → your microphone → Input volume.
- **Windows voice processing:** "Voice Clarity", "Voice Focus" or noise suppression (Windows Settings → System → Sound → your microphone, or the Synaptics/Realtek audio app) can remove claps and soften speech. Try turning it off.
- **How you say it:** say "Hey Jarvis" clearly as one phrase, "hey JAR-vis", facing the laptop. The model learned from computer-generated English voices, so a clear, slightly slower "Jarvis" works best.

Manual tuning: lower `JARVIS_WAKE_THRESHOLD` (for example 0.3) or `JARVIS_CLAP_LEVEL` (for example 0.08) to trigger more easily. If Jarvis then wakes up by itself, raise them a little.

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
"Hey Jarvis" or a double clap (on your PC) wakes it up
You speak → faster-whisper (on your PC) → text
You type ─────────────────────────────────┐
                                          ↓
                         Ollama (on your PC) or Claude (brain, claude-opus-5-5) → answers, or calls a tool
                                   ↓
          tools run on your PC (jarvis/tools/) → results go back to Claude
                                   ↓
                         Claude writes the reply → printed, and spoken by edge-tts
```

- `jarvis/brain_ollama.py` — the free Ollama brain, with the same tools except web search.
- `jarvis/brain.py` — talks to Claude with the SDK's tool runner. Everyday chat uses low effort for speed; messages about reports, summaries or research use medium effort. The instructions are cached to cut cost. If Claude declines a request for safety reasons, the API retries it on a fallback model.
- `jarvis/tools/` — the "hands": one file per skill. Add an app to `WINDOWS_APPS` in `apps.py` to teach Jarvis to open it.
- `jarvis/voice/ears.py` — records from the mic until you stop talking, then turns it into text.
- `jarvis/voice/wakeword.py` — listens for "Hey Jarvis" with openWakeWord and plays the chimes.
- `jarvis/voice/clap.py` — spots claps: short, sudden, loud sounds that die away fast.
- `jarvis/voice/mouth.py` — cleans the reply for speech and says it out loud.
- `jarvis/hud.py` — the desktop HUD window (customtkinter).
- `jarvis/assistant.py` — the HUD's background worker: wake word, listening, thinking and speaking, off the window's thread.
- `jarvis/miccheck.py` — the mic test behind `mic-test.bat`.
- `jarvis/main.py` — the terminal version, and the `--hud` and `--mic-test` switches.

## Cost

With Ollama, Jarvis is free. With Claude, Claude Opus 5.5 costs about $4 per million input tokens and $20 per million output tokens. A normal question costs well under one US cent; a long report with web searches costs a few cents. Web search adds a small fee per search; turn it off with `JARVIS_WEB_SEARCH=off` in `.env`.

## Developer notes

```bat
pip install -r requirements-dev.txt
python -m pytest
```

The tests use a fake Claude API and synthetic audio, fake microphone input and a fake worker for the HUD, so they need no key, credit or microphone.
