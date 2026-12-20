"""Talk with Jarvis: by voice (stage 2) or by typing (stage 1)."""

from __future__ import annotations

import argparse
import sys

import anthropic
from rich.console import Console
from rich.panel import Panel

from jarvis import __version__, config
from jarvis.brain import Brain

TOOL_LABELS = {
    "get_datetime": "checking the clock",
    "get_system_report": "scanning your PC",
    "get_weather": "checking the weather",
    "open_app": "opening an app",
    "open_website": "opening the browser",
    "open_folder": "opening a folder",
    "save_report": "saving the report",
    "list_reports": "looking at your reports",
    "remember": "saving to memory",
    "forget": "updating memory",
    "recall": "checking memory",
    "web_search": "searching the web",
}

console = Console()


def banner() -> None:
    console.print(
        Panel.fit(
            "[bold cyan]J.A.R.V.I.S.[/]  [dim]v" + __version__ + "[/]\n"
            "[dim]Press Enter and speak, or type a message.\n"
            "Commands: /new (fresh chat), /mute, /unmute, /exit[/]",
            border_style="cyan",
        )
    )


def ask_brain(brain: Brain, text: str) -> str | None:
    """Send text to Claude with a live status line. Returns None when the request failed."""
    with console.status("[cyan]thinking…[/]", spinner="dots") as status:
        def on_tool(name: str) -> None:
            status.update(f"[cyan]{TOOL_LABELS.get(name, name)}…[/]")

        try:
            return brain.ask(text, on_tool=on_tool)
        except anthropic.AuthenticationError:
            console.print(
                "[red]I can't sign in to Claude.[/] Run [bold]ant auth login[/] "
                "or put your key in the .env file as ANTHROPIC_API_KEY (see README)."
            )
        except anthropic.PermissionDeniedError as err:
            console.print(f"[red]Claude refused access:[/] {err.message}")
        except anthropic.RateLimitError:
            console.print("[red]Too many requests right now.[/] Wait a moment and try again.")
        except anthropic.APIStatusError as err:
            console.print(f"[red]Claude API error {err.status_code}:[/] {err.message}")
        except anthropic.APIConnectionError:
            console.print("[red]I can't reach Claude.[/] Check your internet connection.")
    return None


def start_voice():
    """Load the microphone and voice. Returns (ears, mouth), or (None, None) if voice can't start."""
    try:
        from jarvis.voice.ears import Ears
        from jarvis.voice.mouth import Mouth

        ears = Ears()
        with console.status("[cyan]loading speech recognition (first run downloads it)…[/]"):
            ears.load()
        import sounddevice as sd

        sd.check_input_settings(samplerate=16_000, channels=1)
        return ears, Mouth()
    except Exception as err:  # missing mic, missing package, download failed
        console.print(f"[yellow]Voice is off: {err}[/]\n[dim]You can still type to Jarvis.[/]")
        return None, None


def speak(mouth, text: str) -> None:
    if mouth is None or not text:
        return
    try:
        with console.status("[cyan]speaking… (Ctrl+C to stop)[/]", spinner="dots"):
            mouth.say(text)
    except KeyboardInterrupt:
        mouth.stop()
        console.print("[dim](stopped)[/]")
    if mouth.using_backup and not getattr(mouth, "_warned", False):
        mouth._warned = True
        console.print("[dim]Using the offline voice because the online voice could not be reached.[/]")


def main() -> None:
    parser = argparse.ArgumentParser(prog="jarvis", description="Your personal AI assistant.")
    parser.add_argument("--text", action="store_true", help="type only: no microphone or voice")
    args = parser.parse_args()

    if sys.platform == "win32":
        # Show emoji and accents correctly in the Windows terminal.
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    banner()
    brain = Brain()
    ears = mouth = None
    if config.VOICE_MODE and not args.text:
        ears, mouth = start_voice()
    muted = False
    if mouth is not None:
        greeting = "At your service" + (f", {config.USER_NAME}." if config.USER_NAME else ".")
        console.print(f"[bold cyan]Jarvis ›[/] {greeting}\n")
        speak(mouth, greeting)

    prompt = "[bold green]You ›[/] " if ears is None else "[bold green]You ›[/] [dim](Enter to speak)[/] "
    while True:
        try:
            text = console.input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[cyan]Jarvis ›[/] Goodbye.")
            return

        if not text:
            if ears is None:
                continue
            try:
                with console.status("[green]listening…[/] [dim](speak now)[/]", spinner="point"):
                    audio = ears.record()
                if audio is None:
                    console.print("[dim]I didn't hear anything.[/]")
                    continue
                with console.status("[cyan]understanding…[/]", spinner="dots"):
                    text = ears.transcribe(audio)
            except KeyboardInterrupt:
                console.print("[dim](cancelled)[/]")
                continue
            if not text:
                console.print("[dim]I couldn't make that out. Try again?[/]")
                continue
            console.print(f"[green]You said ›[/] {text}")

        command = text.lower().strip(" .!")
        if command in {"/exit", "/quit", "exit", "quit", "goodbye jarvis", "bye jarvis"}:
            console.print("[cyan]Jarvis ›[/] Goodbye.")
            if not muted:
                speak(mouth, "Goodbye.")
            return
        if command == "/new":
            brain.reset()
            console.print("[dim]Started a fresh conversation.[/]")
            continue
        if command in {"/mute", "/unmute"}:
            muted = command == "/mute"
            console.print(f"[dim]Voice {'muted' if muted else 'on'}.[/]")
            continue

        reply = ask_brain(brain, text)
        if reply is None:
            continue
        console.print(f"[bold cyan]Jarvis ›[/] {reply}\n")
        if not muted:
            speak(mouth, reply)


if __name__ == "__main__":
    main()
