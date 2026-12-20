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
            "[dim]Say \"Hey Jarvis\", press Enter and speak, or type a message.\n"
            "Commands: /wake (hands-free), /new (fresh chat), /mute, /unmute, /exit[/]",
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


QUIT_WORDS = {"/exit", "/quit", "exit", "quit", "goodbye jarvis", "bye jarvis", "goodbye", "shut down"}
SLEEP_WORDS = {"go to sleep", "that's all", "thats all", "thank you jarvis", "thanks jarvis", "never mind", "nevermind"}


class Session:
    """One running Jarvis: the brain, the voice parts and the settings you can toggle."""

    def __init__(self, brain: Brain, ears=None, mouth=None, wake=None) -> None:
        self.brain = brain
        self.ears = ears
        self.mouth = mouth
        self.wake = wake
        self.muted = False

    def say(self, text: str) -> None:
        if not self.muted:
            speak(self.mouth, text)

    def handle(self, text: str) -> str:
        """Run one thing you said or typed. Returns "quit", "sleep", "wake" or "ok"."""
        command = text.lower().strip(" .!?,")
        if command in QUIT_WORDS:
            console.print("[bold cyan]Jarvis ›[/] Goodbye.")
            self.say("Goodbye.")
            return "quit"
        if command == "/new":
            self.brain.reset()
            console.print("[dim]Started a fresh conversation.[/]")
            return "ok"
        if command in {"/mute", "/unmute"}:
            self.muted = command == "/mute"
            console.print(f"[dim]Voice {'muted' if self.muted else 'on'}.[/]")
            return "ok"
        if command == "/wake":
            return "wake"
        if command in SLEEP_WORDS:
            console.print("[bold cyan]Jarvis ›[/] Very well.")
            self.say("Very well.")
            return "sleep"

        reply = ask_brain(self.brain, text)
        if reply is not None:
            console.print(f"[bold cyan]Jarvis ›[/] {reply}\n")
            self.say(reply)
        return "ok"

    def hear(self, wait: float | None = None) -> str:
        """Record and transcribe one utterance. Returns "" if nothing was said."""
        with console.status("[green]listening…[/] [dim](speak now)[/]", spinner="point"):
            audio = self.ears.record(no_speech_timeout=wait)
        if audio is None:
            return ""
        with console.status("[cyan]understanding…[/]", spinner="dots"):
            text = self.ears.transcribe(audio)
        if text:
            console.print(f"[green]You said ›[/] {text}")
        return text

    def keyboard_loop(self) -> str:
        """Type, or press Enter to speak. Returns "quit" or "wake"."""
        prompt = "[bold green]You ›[/] " if self.ears is None else "[bold green]You ›[/] [dim](Enter to speak)[/] "
        while True:
            try:
                text = console.input(prompt).strip()
            except (EOFError, KeyboardInterrupt):
                console.print()
                return "quit"
            if not text:
                if self.ears is None:
                    continue
                try:
                    text = self.hear()
                except KeyboardInterrupt:
                    console.print("[dim](cancelled)[/]")
                    continue
                if not text:
                    console.print("[dim]I didn't catch that.[/]")
                    continue
            result = self.handle(text)
            if result == "quit":
                return "quit"
            if result == "wake":
                if self.wake is None:
                    console.print("[yellow]The wake word isn't available.[/] Check the message shown at start.")
                    continue
                return "wake"

    def wake_loop(self) -> str:
        """Hands-free: wait for "Hey Jarvis", listen, answer, allow follow-ups. Returns "quit" or "keyboard"."""
        from jarvis.voice.wakeword import chime

        console.print('[dim]Hands-free. Say [bold]"Hey Jarvis"[/]. Press Ctrl+C to type instead.[/]')
        while True:
            try:
                with console.status('[cyan]waiting for "Hey Jarvis"…[/]', spinner="dots12"):
                    self.wake.wait()
                chime("wake")
                text = self.hear()
                # Keep the conversation going without the wake word until you go quiet.
                while text:
                    result = self.handle(text)
                    if result == "quit":
                        return "quit"
                    if result == "sleep" or config.FOLLOW_UP_SECONDS <= 0:
                        break
                    text = self.hear(wait=config.FOLLOW_UP_SECONDS)
                chime("sleep")
            except KeyboardInterrupt:
                if self.mouth is not None:
                    self.mouth.stop()
                console.print("\n[dim]Typing mode. Type /wake to go hands-free again.[/]")
                return "keyboard"


def start_wake_word():
    try:
        from jarvis.voice.wakeword import WakeWord

        wake = WakeWord()
        with console.status("[cyan]loading the wake word…[/]"):
            wake.load()
        return wake
    except Exception as err:
        console.print(f"[yellow]Wake word is off: {err}[/]\n[dim]Press Enter to speak instead.[/]")
        return None


def main() -> None:
    parser = argparse.ArgumentParser(prog="jarvis", description="Your personal AI assistant.")
    parser.add_argument("--text", action="store_true", help="type only: no microphone or voice")
    parser.add_argument("--no-wake", action="store_true", help="start without the wake word (press Enter to speak)")
    parser.add_argument("--hud", action="store_true", help="open the desktop HUD instead of the terminal")
    args = parser.parse_args()

    if args.hud:
        from jarvis.hud import run_hud

        run_hud()
        return

    if sys.platform == "win32":
        # Show emoji and accents correctly in the Windows terminal.
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    banner()
    session = Session(Brain())
    if config.VOICE_MODE and not args.text:
        session.ears, session.mouth = start_voice()
    if session.ears is not None and config.WAKE_WORD:
        session.wake = start_wake_word()

    if session.mouth is not None:
        greeting = "At your service" + (f", {config.USER_NAME}." if config.USER_NAME else ".")
        console.print(f"[bold cyan]Jarvis ›[/] {greeting}\n")
        session.say(greeting)

    mode = "wake" if session.wake is not None and not args.no_wake else "keyboard"
    while mode != "quit":
        mode = session.wake_loop() if mode == "wake" else session.keyboard_loop()
    console.print("[dim]Jarvis is off.[/]")


if __name__ == "__main__":
    main()
