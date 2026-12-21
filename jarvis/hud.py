"""Stage 4: the JARVIS heads-up display, a dark desktop window with a live arc reactor."""

from __future__ import annotations

import math
import queue
import time
from datetime import datetime

import customtkinter as ctk
import psutil

from jarvis import __version__, config
from jarvis.assistant import Assistant

BG = "#03070d"
PANEL = "#08121c"
LINE = "#12324a"
TEXT = "#cfe9ff"
DIM = "#5f7d95"
FONT = "Consolas"

# Main colour of the reactor in each state.
STATE_COLORS = {
    "loading": "#5f7d95",
    "idle": "#22d3ee",
    "listening": "#34d399",
    "thinking": "#fbbf24",
    "speaking": "#38bdf8",
}
STATE_TITLES = {
    "loading": "BOOTING",
    "idle": "STANDING BY",
    "listening": "LISTENING",
    "thinking": "PROCESSING",
    "speaking": "SPEAKING",
}


def mix(color: str, background: str, amount: float) -> str:
    """Blend `color` into `background`; amount 1 = full colour, 0 = background. Tk has no alpha."""
    amount = max(0.0, min(1.0, amount))
    c = [int(color[i : i + 2], 16) for i in (1, 3, 5)]
    b = [int(background[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(bb + (cc - bb) * amount):02x}" for cc, bb in zip(c, b))


class Reactor(ctk.CTkCanvas):
    """The animated arc reactor in the middle of the HUD."""

    def __init__(self, master, size: int = 360) -> None:
        super().__init__(master, width=size, height=size, bg=BG, highlightthickness=0)
        self.size = size
        self.state = "loading"
        self.started = time.monotonic()

    def draw(self) -> None:
        t = time.monotonic() - self.started
        color = STATE_COLORS.get(self.state, STATE_COLORS["idle"])
        c = self.size / 2
        speed = {"thinking": 3.0, "listening": 1.6, "speaking": 1.2}.get(self.state, 0.5)
        if self.state == "speaking":
            pulse = 0.55 + 0.45 * abs(math.sin(t * 7.0)) * (0.6 + 0.4 * math.sin(t * 2.3))
        elif self.state == "listening":
            pulse = 0.75 + 0.25 * math.sin(t * 5.0)
        else:
            pulse = 0.6 + 0.2 * math.sin(t * 1.5)
        self.delete("all")

        # Soft glow behind everything.
        for i in range(10, 0, -1):
            r = c * 0.18 + i * c * 0.045 * pulse
            self.create_oval(c - r, c - r, c + r, c + r, fill=mix(color, BG, 0.05 + 0.02 * (10 - i)), outline="")

        # Tick ring.
        for i in range(72):
            a = math.radians(i * 5 + t * 6)
            inner = c * (0.88 if i % 6 == 0 else 0.92)
            self.create_line(
                c + inner * math.cos(a), c + inner * math.sin(a),
                c + c * 0.96 * math.cos(a), c + c * 0.96 * math.sin(a),
                fill=mix(color, BG, 0.55 if i % 6 == 0 else 0.25), width=2 if i % 6 == 0 else 1,
            )

        # Rotating arc segments, two rings turning opposite ways.
        for ring, (radius, width, segments, direction) in enumerate(((0.8, 6, 3, 1), (0.66, 3, 5, -1))):
            r = c * radius
            span = 360 / segments
            for s in range(segments):
                start = (s * span + direction * t * 40 * speed) % 360
                self.create_arc(c - r, c - r, c + r, c + r, start=start, extent=span * 0.62,
                                style="arc", outline=mix(color, BG, 0.9 if ring == 0 else 0.6), width=width)

        # Inner rings and the bright core.
        for radius, amount in ((0.5, 0.35), (0.42, 0.5)):
            r = c * radius
            self.create_oval(c - r, c - r, c + r, c + r, outline=mix(color, BG, amount), width=2)
        for i in range(8):
            a = math.radians(i * 45 - t * 25 * speed)
            r1, r2 = c * 0.22, c * 0.38
            self.create_line(c + r1 * math.cos(a), c + r1 * math.sin(a), c + r2 * math.cos(a), c + r2 * math.sin(a),
                             fill=mix(color, BG, 0.45), width=3)
        r = c * 0.2 * (0.85 + 0.15 * pulse)
        self.create_oval(c - r, c - r, c + r, c + r, fill=mix(color, BG, 0.35 + 0.4 * pulse), outline=color, width=2)
        r *= 0.55
        self.create_oval(c - r, c - r, c + r, c + r, fill=mix("#ffffff", color, 0.5 + 0.4 * pulse), outline="")


class StatBar(ctk.CTkFrame):
    def __init__(self, master, label: str) -> None:
        super().__init__(master, fg_color="transparent")
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text=label, font=(FONT, 12), text_color=DIM).pack(side="left")
        self.value = ctk.CTkLabel(top, text="--", font=(FONT, 12, "bold"), text_color=TEXT)
        self.value.pack(side="right")
        self.bar = ctk.CTkProgressBar(self, height=6, progress_color=STATE_COLORS["idle"], fg_color=LINE)
        self.bar.set(0)
        self.bar.pack(fill="x", pady=(2, 10))

    def update_value(self, fraction: float, text: str) -> None:
        fraction = max(0.0, min(1.0, fraction))
        self.bar.set(fraction)
        self.bar.configure(progress_color="#f87171" if fraction > 0.9 else "#fbbf24" if fraction > 0.75
                           else STATE_COLORS["idle"])
        self.value.configure(text=text)


class Hud(ctk.CTk):
    def __init__(self, assistant: Assistant | None = None) -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title("J.A.R.V.I.S.")
        self.geometry("1180x720")
        self.minsize(980, 620)
        self.configure(fg_color=BG)
        self.assistant = assistant or Assistant()
        self._build()
        self.bind("<Escape>", lambda _e: self.assistant.stop_speaking())
        self.protocol("WM_DELETE_WINDOW", self.close)
        psutil.cpu_percent(interval=None)  # first call primes the counter

    # ----- layout -----
    def _panel(self, master, title: str) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(master, fg_color=PANEL, border_color=LINE, border_width=1, corner_radius=10)
        ctk.CTkLabel(frame, text=title, font=(FONT, 12, "bold"), text_color=STATE_COLORS["idle"]).pack(
            anchor="w", padx=14, pady=(10, 6))
        return frame

    def _build(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=3, sticky="ew", padx=20, pady=(14, 4))
        ctk.CTkLabel(header, text="J . A . R . V . I . S", font=(FONT, 22, "bold"),
                     text_color=STATE_COLORS["idle"]).pack(side="left")
        ctk.CTkLabel(header, text=f"  v{__version__}", font=(FONT, 12), text_color=DIM).pack(side="left", pady=(6, 0))
        self.clock = ctk.CTkLabel(header, text="", font=(FONT, 22, "bold"), text_color=TEXT)
        self.clock.pack(side="right")
        self.date = ctk.CTkLabel(header, text="", font=(FONT, 12), text_color=DIM)
        self.date.pack(side="right", padx=14, pady=(6, 0))

        # Left: system status.
        left = self._panel(self, "SYSTEM STATUS")
        left.grid(row=1, column=0, sticky="nsw", padx=(20, 10), pady=10)
        left.configure(width=260)
        inner = ctk.CTkFrame(left, fg_color="transparent", width=230)
        inner.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        self.cpu = StatBar(inner, "CPU")
        self.ram = StatBar(inner, "MEMORY")
        self.disk = StatBar(inner, "DISK")
        self.battery = StatBar(inner, "BATTERY")
        for bar in (self.cpu, self.ram, self.disk, self.battery):
            bar.pack(fill="x")
        self.uptime = ctk.CTkLabel(inner, text="", font=(FONT, 12), text_color=DIM, justify="left")
        self.uptime.pack(anchor="w", pady=(4, 0))
        ctk.CTkLabel(inner, text=f"BRAIN\n{config.OLLAMA_MODEL + ' (Ollama)' if config.BRAIN == 'ollama' else config.MODEL}", font=(FONT, 11), text_color=DIM, justify="left").pack(
            anchor="w", side="bottom")

        # Centre: reactor.
        centre = ctk.CTkFrame(self, fg_color="transparent")
        centre.grid(row=1, column=1, sticky="nsew", pady=10)
        self.reactor = Reactor(centre, size=360)
        self.reactor.pack(expand=True, pady=(20, 6))
        self.state_label = ctk.CTkLabel(centre, text="BOOTING", font=(FONT, 20, "bold"),
                                        text_color=STATE_COLORS["loading"])
        self.state_label.pack()
        self.activity = ctk.CTkLabel(centre, text="", font=(FONT, 13), text_color=DIM)
        self.activity.pack(pady=(2, 20))

        # Right: conversation log.
        right = self._panel(self, "CONVERSATION")
        right.grid(row=1, column=2, sticky="nsew", padx=(10, 20), pady=10)
        self.log = ctk.CTkTextbox(right, fg_color=PANEL, text_color=TEXT, font=(FONT, 13), wrap="word")
        self.log.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        tb = self.log._textbox
        tb.tag_configure("you", foreground=STATE_COLORS["listening"], font=(FONT, 12, "bold"))
        tb.tag_configure("jarvis", foreground=STATE_COLORS["idle"], font=(FONT, 12, "bold"))
        tb.tag_configure("info", foreground=DIM)
        tb.tag_configure("error", foreground="#f87171")
        self.log.configure(state="disabled")

        # Bottom: input bar.
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=2, column=0, columnspan=3, sticky="ew", padx=20, pady=(0, 16))
        bottom.grid_columnconfigure(1, weight=1)
        self.mic = ctk.CTkButton(bottom, text="🎙  TALK", width=110, height=40, font=(FONT, 13, "bold"),
                                 fg_color=LINE, hover_color="#1b4a6b", command=self.assistant.listen_now)
        self.mic.grid(row=0, column=0, padx=(0, 10))
        self.entry = ctk.CTkEntry(bottom, height=40, font=(FONT, 14), fg_color=PANEL, border_color=LINE,
                                  text_color=TEXT, placeholder_text='Type to Jarvis, say "Hey Jarvis", or clap twice…')
        self.entry.grid(row=0, column=1, sticky="ew")
        self.entry.bind("<Return>", lambda _e: self.send())
        ctk.CTkButton(bottom, text="SEND", width=90, height=40, font=(FONT, 13, "bold"), fg_color="#0e7490",
                      hover_color="#155e75", command=self.send).grid(row=0, column=2, padx=(10, 0))
        self.mute = ctk.CTkButton(bottom, text="🔊", width=44, height=40, fg_color=LINE, hover_color="#1b4a6b",
                                  command=self.toggle_mute)
        self.mute.grid(row=0, column=3, padx=(10, 0))
        ctk.CTkButton(bottom, text="■ STOP", width=80, height=40, font=(FONT, 12, "bold"), fg_color=LINE,
                      hover_color="#7f1d1d", command=self.assistant.stop_speaking).grid(row=0, column=4, padx=(10, 0))

    # ----- actions -----
    def send(self) -> None:
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, "end")
        self.write("you", text)
        self.assistant.submit(text)

    def toggle_mute(self) -> None:
        muted = not self.assistant.muted
        self.assistant.submit("/mute" if muted else "/unmute")
        self.mute.configure(text="🔇" if muted else "🔊")

    def write(self, kind: str, text: str) -> None:
        self.log.configure(state="normal")
        tb = self.log._textbox
        if kind == "you":
            tb.insert("end", "YOU\n", "you")
            tb.insert("end", text + "\n\n")
        elif kind == "jarvis":
            tb.insert("end", "JARVIS\n", "jarvis")
            tb.insert("end", text + "\n\n")
        else:
            tb.insert("end", text + "\n\n", kind)
        tb.see("end")
        self.log.configure(state="disabled")

    def set_state(self, state: str) -> None:
        self.reactor.state = state
        self.state_label.configure(text=STATE_TITLES.get(state, state.upper()),
                                   text_color=STATE_COLORS.get(state, STATE_COLORS["idle"]))

    # ----- loops -----
    def _poll_events(self) -> None:
        try:
            while True:
                kind, value = self.assistant.events.get_nowait()
                if kind == "state":
                    self.set_state(value)
                elif kind == "activity":
                    self.activity.configure(text=value)
                elif kind == "user":
                    self.write("you", value)
                elif kind in ("jarvis", "info", "error"):
                    self.write(kind, value)
                elif kind == "quit":
                    self.after(400, self.close)
        except queue.Empty:
            pass
        self.after(80, self._poll_events)

    def _animate(self) -> None:
        self.reactor.draw()
        self.after(33, self._animate)

    def _tick(self) -> None:
        now = datetime.now()
        self.clock.configure(text=now.strftime("%I:%M:%S %p"))
        self.date.configure(text=now.strftime("%A, %B %d, %Y").upper())
        self.after(1000, self._tick)

    def _update_stats(self) -> None:
        cpu = psutil.cpu_percent(interval=None)
        self.cpu.update_value(cpu / 100, f"{cpu:.0f}%")
        vm = psutil.virtual_memory()
        self.ram.update_value(vm.percent / 100, f"{vm.used / 1024**3:.1f}/{vm.total / 1024**3:.0f} GB")
        try:
            du = psutil.disk_usage(config.PROJECT_DIR.anchor or "/")
            self.disk.update_value(du.percent / 100, f"{du.free / 1024**3:.0f} GB free")
        except OSError:
            pass
        battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
        if battery is None:
            self.battery.update_value(0, "n/a")
        else:
            plug = " ⚡" if battery.power_plugged else ""
            # The battery bar warns when it is LOW, so show it inverted for colouring.
            self.battery.bar.set(battery.percent / 100)
            self.battery.bar.configure(progress_color="#f87171" if battery.percent < 20 else STATE_COLORS["idle"])
            self.battery.value.configure(text=f"{battery.percent:.0f}%{plug}")
        up = int(time.time() - psutil.boot_time())
        self.uptime.configure(text=f"UPTIME  {up // 86400}d {up % 86400 // 3600}h {up % 3600 // 60}m")
        self.after(2000, self._update_stats)

    def run(self) -> None:
        self.assistant.start()
        self._poll_events()
        self._animate()
        self._tick()
        self._update_stats()
        self.entry.focus_set()
        self.mainloop()

    def close(self) -> None:
        self.assistant.shutdown()
        self.destroy()


def run_hud() -> None:
    import sys
    import traceback

    if sys.stdout is None or sys.stderr is None:
        # Started without a console (pythonw): send output and crashes to data/jarvis.log.
        log = open(config.DATA_DIR / "jarvis.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log
    try:
        Hud().run()
    except Exception:
        traceback.print_exc()
        raise
