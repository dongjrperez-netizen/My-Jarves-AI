"""Terminal chat with Jarvis (stage 1: text)."""

from __future__ import annotations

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
            "[dim]Type your message. Commands: /new (fresh chat), /exit[/]",
            border_style="cyan",
        )
    )


def main() -> None:
    if sys.platform == "win32":
        # Show emoji and accents correctly in the Windows terminal.
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    banner()
    brain = Brain()
    while True:
        try:
            text = console.input("[bold green]You ›[/] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[cyan]Jarvis ›[/] Goodbye.")
            return
        if not text:
            continue
        if text.lower() in {"/exit", "/quit", "exit", "quit"}:
            console.print("[cyan]Jarvis ›[/] Goodbye.")
            return
        if text.lower() == "/new":
            brain.reset()
            console.print("[dim]Started a fresh conversation.[/]")
            continue

        with console.status("[cyan]thinking…[/]", spinner="dots") as status:
            def on_tool(name: str) -> None:
                status.update(f"[cyan]{TOOL_LABELS.get(name, name)}…[/]")

            try:
                reply = brain.ask(text, on_tool=on_tool)
            except anthropic.AuthenticationError:
                console.print(
                    "[red]I can't sign in to Claude.[/] Run [bold]ant auth login[/] "
                    "or put your key in the .env file as ANTHROPIC_API_KEY (see README)."
                )
                continue
            except anthropic.PermissionDeniedError as err:
                console.print(f"[red]Claude refused access:[/] {err.message}")
                continue
            except anthropic.RateLimitError:
                console.print("[red]Too many requests right now.[/] Wait a moment and try again.")
                continue
            except anthropic.APIStatusError as err:
                console.print(f"[red]Claude API error {err.status_code}:[/] {err.message}")
                continue
            except anthropic.APIConnectionError:
                console.print("[red]I can't reach Claude.[/] Check your internet connection.")
                continue
        console.print(f"[bold cyan]Jarvis ›[/] {reply}\n")


if __name__ == "__main__":
    main()
