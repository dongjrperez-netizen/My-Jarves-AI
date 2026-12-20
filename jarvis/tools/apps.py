"""Open apps, folders and websites on the user's computer."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import webbrowser

from anthropic import beta_tool

# Friendly name -> Windows command. Extend this list with your own apps.
WINDOWS_APPS = {
    "notepad": "notepad",
    "calculator": "calc",
    "paint": "mspaint",
    "file explorer": "explorer",
    "explorer": "explorer",
    "task manager": "taskmgr",
    "command prompt": "cmd",
    "powershell": "powershell",
    "settings": "ms-settings:",
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "firefox": "firefox",
    "vs code": "code",
    "vscode": "code",
    "visual studio code": "code",
    "spotify": "spotify:",
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt",
    "outlook": "outlook",
    "camera": "microsoft.windows.camera:",
    "snipping tool": "snippingtool",
}

WEBSITES = {
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "facebook": "https://www.facebook.com",
    "github": "https://github.com",
    "claude": "https://claude.ai",
}


def _launch(target: str) -> None:
    if platform.system() == "Windows":
        # "start" finds apps on PATH, registered apps (chrome, winword) and URI schemes (ms-settings:).
        subprocess.Popen(["cmd", "/c", "start", "", target], shell=False)
    elif platform.system() == "Darwin":
        subprocess.Popen(["open", "-a", target])
    else:
        exe = shutil.which(target)
        if exe is None:
            raise FileNotFoundError(target)
        subprocess.Popen([exe])


@beta_tool
def open_app(name: str) -> str:
    """Open an app on this computer, such as Notepad, Calculator, Chrome, VS Code, Spotify,
    File Explorer, Settings or Task Manager. Also opens well-known websites like YouTube or Gmail.

    Args:
        name: The app or site name as the user said it, e.g. "chrome" or "youtube".
    """
    key = name.strip().lower()
    if key in WEBSITES:
        webbrowser.open(WEBSITES[key])
        return f"Opened {key} in the browser."
    target = WINDOWS_APPS.get(key)
    if target is None:
        known = ", ".join(sorted(set(WINDOWS_APPS) | set(WEBSITES)))
        return f"I don't know an app called {name!r}. Apps I can open: {known}."
    try:
        _launch(target)
    except (OSError, FileNotFoundError) as err:
        return f"Could not open {name}: {err}"
    return f"Opening {name}."


@beta_tool
def open_website(url: str) -> str:
    """Open a web page in the default browser.

    Args:
        url: The full address, e.g. "https://www.wikipedia.org".
    """
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    webbrowser.open(url)
    return f"Opened {url}."


@beta_tool
def open_folder(folder: str) -> str:
    """Open a common folder in File Explorer.

    Args:
        folder: One of "documents", "downloads", "desktop", "pictures", "music", "videos", "reports".
    """
    from jarvis import config

    key = folder.strip().lower()
    path = config.REPORTS_DIR if key == "reports" else os.path.join(os.path.expanduser("~"), key.capitalize())
    if not os.path.isdir(path):
        return f"Folder not found: {path}"
    if platform.system() == "Windows":
        os.startfile(path)  # type: ignore[attr-defined]
    elif platform.system() == "Darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])
    return f"Opened {path}."
