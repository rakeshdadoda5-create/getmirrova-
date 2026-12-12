"""
app.py - Getmirrova: a simple Tkinter launcher for Android screen mirroring.
Author: Rakesh Dadoda
Built on scrcpy (Apache 2.0 license).

Requirements:
  - Python 3.10+ (Tkinter is included with the normal Python installer)
  - Getmirrova core files (scrcpy.exe and adb.exe, in one folder).
    On Windows the app can download them for you the first time.
      * Either add that folder to your PATH,
      * or set GETMIRROVA_FOLDER below to that folder

Run:
  python app.py
"""

import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import tkinter.font as tkfont
import urllib.request
import zipfile
from datetime import datetime
from typing import cast
from tkinter import filedialog, messagebox, ttk
from typing import TypedDict, cast


class Theme(TypedDict):
    bg: str
    panel: str
    field: str
    line: str
    text: str
    muted: str
    title: str
    accent: str
    accent_hover: str
    accent_text: str
    hover: str
    hdr_l: tuple[int, int, int]
    hdr_r: tuple[int, int, int]
    hdr_a: str
    log_bg: str
    log_fg: str


# ----------------------------------------------------------------------
# Set this if the Getmirrova core files are NOT on your PATH. Example (Windows):
#   GETMIRROVA_FOLDER = r"C:\scrcpy"
# The folder must contain scrcpy.exe and adb.exe (the core files)
# ----------------------------------------------------------------------
GETMIRROVA_FOLDER = ""

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


# Folder where this app (or Getmirrova.exe) lives
APP_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))

# ----------------------------------------------------------------------
# Themes (look of the app). The app uses Sunset. Press F9 to try the others.
# You can edit the colors or add your own theme here.
# ----------------------------------------------------------------------
THEMES: dict[str, Theme] = {
    "Navy Night": {
        "bg": "#0a0e28", "panel": "#141a45", "field": "#0d1233", "line": "#2c3880", "text": "#eef1ff",
        "muted": "#8f99cf", "title": "#00c8ff", "accent": "#0090ff", "accent_hover": "#2aa6ff",
        "accent_text": "#ffffff", "hover": "#1f2a6b", "hdr_l": (22, 30, 120), "hdr_r": (120, 36, 150),
        "hdr_a": "#7fe3ff", "log_bg": "#060a1c", "log_fg": "#b8ffd8",
    },
    "Neon Green": {
        "bg": "#050805", "panel": "#0e1a0f", "field": "#0a120b", "line": "#1f5a30", "text": "#d8ffe4",
        "muted": "#6fa380", "title": "#39ff88", "accent": "#1fd66a", "accent_hover": "#4dff95",
        "accent_text": "#04120a", "hover": "#17301b", "hdr_l": (4, 40, 14), "hdr_r": (0, 100, 45),
        "hdr_a": "#39ff88", "log_bg": "#020402", "log_fg": "#39ff88",
    },
    "Light Clean": {
        "bg": "#f6f4ff", "panel": "#ffffff", "field": "#ffffff", "line": "#cfc8f5", "text": "#1b1740",
        "muted": "#8a86b0", "title": "#6c4cff", "accent": "#6c4cff", "accent_hover": "#8266ff",
        "accent_text": "#ffffff", "hover": "#ece8ff", "hdr_l": (108, 76, 255), "hdr_r": (255, 95, 162),
        "hdr_a": "#ffe27a", "log_bg": "#ffffff", "log_fg": "#1b1740",
    },
    "Sunset": {
        "bg": "#1c0f1f", "panel": "#2d1630", "field": "#24122a", "line": "#6a2f5c", "text": "#fff0f5",
        "muted": "#c79ab8", "title": "#ffb454", "accent": "#ff5a8a", "accent_hover": "#ff7fa5",
        "accent_text": "#ffffff", "hover": "#43204a", "hdr_l": (120, 30, 90), "hdr_r": (255, 120, 60),
        "hdr_a": "#ffe0a0", "log_bg": "#150a18", "log_fg": "#ffd9a8",
    },
}
DEFAULT_THEME = "Sunset"
SETTINGS_FILE = os.path.join(APP_DIR, "getmirrova_settings.json")


def load_settings() -> dict[str, object]:
    """Read saved settings (theme, animation on/off)."""
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            data: object = json.load(f)
        if isinstance(data, dict):
            result: dict[str, object] = {}
            for key, value in cast(dict[object, object], data).items():
                if isinstance(key, str):
                    result[key] = value
            return result
        return {}
    except Exception:
        return {}


def save_settings(**changes: object) -> None:
    """Remember settings for next time (ignore if the folder is read-only)."""
    data = load_settings()
    data.update(changes)
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        pass


def load_theme() -> str:
    name = load_settings().get("theme", DEFAULT_THEME)
    return name if isinstance(name, str) and name in THEMES else DEFAULT_THEME


def save_theme(name: str) -> None:
    save_settings(theme=name)


def _hex_rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    return r, g, b


def _mix(c1: tuple[int, int, int], c2: tuple[int, int, int], f: float) -> str:
    """Mix two (r, g, b) colors; f=0 gives c1, f=1 gives c2. Returns '#rrggbb'."""
    f = max(0.0, min(1.0, f))
    return "#%02x%02x%02x" % tuple(int(c1[i] + (c2[i] - c1[i]) * f) for i in range(3))


def find_tool(name: str) -> str | None:
    """Return the full path of a core tool, or None if not found.
    Looks in GETMIRROVA_FOLDER, then next to the app, then in PATH."""
    exe = name + (".exe" if os.name == "nt" else "")
    for folder in (GETMIRROVA_FOLDER, APP_DIR, os.path.join(APP_DIR, "core")):
        if folder:
            candidate = os.path.join(folder, exe)
            if os.path.isfile(candidate):
                return candidate
    return shutil.which(name)


CORE_API = "https://api.github.com/repos/Genymobile/scrcpy/releases/latest"


from typing import Callable


def download_core(log: Callable[[str], None]) -> None:
    """Download the Getmirrova core files (Windows) into the 'core' folder next to the app."""
    req = urllib.request.Request(CORE_API, headers={"User-Agent": "getmirrova"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    asset = None
    for a in data.get("assets", []):
        if a["name"].startswith("scrcpy-win64-") and a["name"].endswith(".zip"):
            asset = a
            break
    if asset is None:
        raise RuntimeError("Windows core files were not found online.")

    log("Downloading " + asset["name"] + " ...")
    tmp_zip = os.path.join(tempfile.gettempdir(), asset["name"])
    urllib.request.urlretrieve(asset["browser_download_url"], tmp_zip)

    log("Extracting files ...")
    core = os.path.join(APP_DIR, "core")
    os.makedirs(core, exist_ok=True)
    core_abs = os.path.abspath(core)
    with zipfile.ZipFile(tmp_zip) as z:
        names = [n for n in z.namelist() if n and not n.endswith("/")]
        top = names[0].split("/")[0] if names else ""
        strip = bool(top) and all(n.startswith(top + "/") for n in names)
        for n in names:
            rel = n.split("/", 1)[1] if strip else n
            target = os.path.abspath(os.path.join(core, rel))
            if not target.startswith(core_abs):
                continue  # safety: ignore odd paths
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(n) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
    try:
        os.remove(tmp_zip)
    except OSError:
        pass


def run_cmd(args: list[str], timeout: int = 15):
    """Run a command and return (exit_code, output_text)."""
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
        return result.returncode, (result.stdout + result.stderr).strip()
    except FileNotFoundError:
        return 1, "Command not found: " + str(args[0])
    except subprocess.TimeoutExpired:
        return 1, "Command timed out."


class GetmirrovaApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Getmirrova Launcher")
        self._set_icon()
        self.geometry("580x730")
        self.minsize(540, 690)
        self.theme_name = load_theme()
        self.t: Theme = THEMES[self.theme_name]
        self.anim_var = tk.BooleanVar(value=bool(load_settings().get("animate", True)))
        self._phase = 0.0
        self._tick = 0.0
        self._anim_id = None
        self._apply_theme()

        # The core program file names must stay "scrcpy" and "adb"
        self.scrcpy = find_tool("scrcpy")
        self.adb = find_tool("adb")
        self.process: subprocess.Popen[str] | None = None

        self._build_ui()
        self.after(150, self._start_anim)
        self._check_tools()
        self.refresh_devices()

    def _apply_theme(self):
        """Apply the current theme (self.t) to all widgets."""
        t = self.t
        self.configure(bg=str(t["bg"]))
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure(".", background=t["bg"], foreground=t["text"], fieldbackground=t["field"],
                     bordercolor=t["line"], lightcolor=t["line"], darkcolor=t["line"],
                     troughcolor=t["field"], focuscolor=t["bg"], font=("Segoe UI", 10))
        st.configure("TFrame", background=t["bg"])
        st.configure("TLabel", background=t["bg"], foreground=t["text"])
        st.configure("TLabelframe", background=t["bg"], bordercolor=t["line"], relief="solid")
        st.configure("TLabelframe.Label", background=t["bg"], foreground=t["title"],
                     font=("Segoe UI", 10, "bold"))
        st.configure("TButton", background=t["panel"], foreground=t["text"],
                     bordercolor=t["line"], padding=(14, 7), relief="flat")
        st.map("TButton",
               background=[("active", t["hover"]), ("disabled", t["bg"])],
               foreground=[("disabled", t["muted"])])
        st.configure("Accent.TButton", background=t["accent"], foreground=t["accent_text"],
                     bordercolor=t["accent"], padding=(14, 10), font=("Segoe UI", 11, "bold"))
        st.map("Accent.TButton",
               background=[("active", str(t["accent_hover"])), ("disabled", str(t["panel"]))],
             foreground=[("disabled", str(t["muted"]))])
        st.configure("TCheckbutton", background=t["bg"], foreground=t["text"])
        st.map("TCheckbutton",
               background=[("active", t["bg"])],
               indicatorbackground=[("selected", t["accent"]), ("!selected", t["field"])],
               indicatorforeground=[("selected", t["accent_text"])])
        st.configure("Header.TCheckbutton", background=t["panel"], foreground=t["text"])
        st.map("Header.TCheckbutton",
               background=[("active", t["hover"])],
               indicatorbackground=[("selected", t["accent"]), ("!selected", t["field"])],
               indicatorforeground=[("selected", t["accent_text"])])
        st.configure("TEntry", fieldbackground=t["field"], foreground=t["text"],
                     insertcolor=t["text"])
        st.configure("TCombobox", fieldbackground=t["field"], background=t["panel"],
                     foreground=t["text"], arrowcolor=t["text"], bordercolor=t["line"])
        st.map("TCombobox",
               fieldbackground=[("readonly", t["field"])],
               foreground=[("readonly", t["text"])],
               selectbackground=[("readonly", t["field"])],
               selectforeground=[("readonly", t["text"])])
        st.configure("Vertical.TScrollbar", background=t["panel"], troughcolor=t["bg"],
                     arrowcolor=t["text"], bordercolor=t["bg"])
        # drop-down lists of the combo boxes (used when they are created)
        getattr(self, "option_add")("*TCombobox*Listbox.background", t["field"])
        getattr(self, "option_add")("*TCombobox*Listbox.foreground", t["text"])
        getattr(self, "option_add")("*TCombobox*Listbox.selectBackground", t["accent"])
        getattr(self, "option_add")("*TCombobox*Listbox.selectForeground", t["accent_text"])

        # widgets that are not ttk (only exist after the UI is built)
        if hasattr(self, "log"):
            self.log.configure(bg=t["log_bg"], fg=t["log_fg"], insertbackground=t["log_fg"],
                               highlightbackground=t["line"], highlightcolor=t["line"])
        if hasattr(self, "header"):
            self.header.configure(bg=t["bg"])
            self._draw_header(self.header, self.header.winfo_width() or 580)
            self._restyle_popdowns(self)
        if hasattr(self, "footer"):
            self.footer.configure(bg=t["bg"])
            self._draw_footer(self.footer, self.footer.winfo_width() or 580)

    def _restyle_popdowns(self, widget: tk.Misc) -> None:
        """Recolor the drop-down lists of combo boxes that already exist."""
        t = self.t
        for child in widget.winfo_children():
            if isinstance(child, ttk.Combobox):
                try:
                    pop = self.tk.call("ttk::combobox::PopdownWindow", str(child))
                    self.tk.call(str(pop) + ".f.l", "configure",
                                 "-background", t["field"], "-foreground", t["text"],
                                 "-selectbackground", t["accent"],
                                 "-selectforeground", t["accent_text"])
                except tk.TclError:
                    pass
            self._restyle_popdowns(child)

    def set_theme(self, name: str) -> None:
        """Switch to another theme and remember it."""
        if name not in THEMES:
            return
        self.theme_name = name
        self.t = THEMES[name]
        self._apply_theme()
        save_theme(name)

    # ------------------------------------------------------------------
    # Animated header (gradient + bubbles + shimmering name) and glow line
    # ------------------------------------------------------------------
    HEADER_H = 76
    WORD = "GETMIRROVA"

    def _draw_header(self, canvas: tk.Canvas, width: int) -> None:
        """Build the header scene. _paint_header() then recolors it every frame."""
        t = self.t
        h = self.HEADER_H
        canvas.delete("all")
        step = 6
        self._strips = [
            canvas.create_rectangle(i * step, 0, i * step + step, h, fill=t["bg"], outline="")
            for i in range(width // step + 2)
        ]
        self._bubbles: list[list[int | float]] = []
        for _ in range(16):
            r = random.uniform(2, 6)
            bubble_x, bubble_y = random.uniform(0, width), random.uniform(0, h)
            item = canvas.create_oval(bubble_x - r, bubble_y - r, bubble_x + r, bubble_y + r, fill="#ffffff", outline="")
            try:
                canvas.itemconfigure(item, stipple="gray25")
            except tk.TclError:
                pass
            self._bubbles.append([item, bubble_x, bubble_y, r, random.uniform(0.25, 0.9)])
        big = tkfont.Font(family="Segoe UI", size=26, weight="bold")
        self._letters: list[tuple[int, int]] = []
        for i, ch in enumerate(self.WORD):
            x: int = 24 + big.measure(self.WORD[:i])
            item: int = canvas.create_text(x, h // 2, anchor="w", text=ch, font=big, fill="#ffffff")
            self._letters.append((item, x))
        self._hline = canvas.create_line(0, h - 1, width, h - 1, fill=t["title"], dash=(10, 6))
        self._hwidth = width
        self._paint_header()

    def _paint_header(self):
        """Recolor/move header items for the current animation time."""
        c = self.header
        t = self.t
        if not getattr(self, "_strips", None):
            return
        left, right = t["hdr_l"], t["hdr_r"]
        n = len(self._strips)
        for i, item in enumerate(self._strips):
            f = (i / max(n - 1, 1) + self._phase) % 1.0
            tri = 1 - abs(2 * f - 1)          # 0 -> 1 -> 0, so the loop has no seam
            c.itemconfigure(item, fill=_mix(left, right, tri))
        # shimmering logo name
        count = len(self._letters)
        pos = (self._tick * 6) % (count + 8) - 4
        accent = _hex_rgb(t["hdr_a"])
        h = self.HEADER_H
        for i, (item, x) in enumerate(self._letters):
            glow = max(0.0, 1.0 - abs(i - pos) / 2.5)
            base = cast(tuple[int, int, int], (215, 224, 255) if i < 3 else accent)
            c.itemconfigure(item, fill=_mix(base, (255, 255, 255), glow))
            c.coords(item, x, h // 2 + math.sin(self._tick * 3 + i * 0.6) * 2)
        c.itemconfigure(self._hline, dashoffset=int(self._tick * 25) % 16)

    def _step_bubbles(self):
        c = self.header
        h = self.HEADER_H
        for b in self._bubbles:
            item_id = cast(int, b[0])
            x = cast(float, b[1])
            y = cast(float, b[2])
            r = cast(float, b[3])
            sp = cast(float, b[4])
            y -= sp
            x += math.sin(self._tick * 2 + r) * 0.3
            if y < -r:
                y = h + r
                x = random.uniform(0, self._hwidth)
            b[1], b[2] = x, y
            c.coords(item_id, x - r, y - r, x + r, y + r)

    def _draw_footer(self, canvas: tk.Canvas, width: int) -> None:
        """Thin glow line at the bottom of the window."""
        canvas.delete("all")
        step = 8
        self._fstrips = [
            canvas.create_rectangle(i * step, 0, i * step + step, 6, fill=self.t["bg"], outline="")
            for i in range(width // step + 2)
        ]
        self._paint_footer()

    def _paint_footer(self):
        t = self.t
        strips = getattr(self, "_fstrips", None)
        if not strips:
            return
        dark = _mix(_hex_rgb(t["bg"]), _hex_rgb(t["title"]), 0.15)
        glow = _hex_rgb(t["title"])
        base = _hex_rgb(dark)
        n = len(strips)
        pos = (self._tick * 0.35) % 1.5 - 0.25
        for i, item in enumerate(strips):
            b = max(0.0, 1.0 - abs(i / max(n - 1, 1) - pos) / 0.2)
            self.footer.itemconfigure(item, fill=_mix(base, glow, b))

    def _start_anim(self):
        """Start (or stop) the animation depending on the checkbox."""
        if self._anim_id is not None:
            try:
                self.after_cancel(self._anim_id)
            except Exception:
                pass
            self._anim_id = None
        if self.anim_var.get():
            self._anim_id = self.after(40, self._animate)
        else:
            self._tick = -100.0       # still picture: no shimmer highlight
            self._paint_header()
            self._paint_footer()

    def _stop_anim(self):
        if self._anim_id is not None:
            try:
                self.after_cancel(self._anim_id)
            except Exception:
                pass
            self._anim_id = None

    def _hotkey_theme(self):
        """F9: switch to the next theme (no visible button)."""
        names = list(THEMES)
        nxt = names[(names.index(self.theme_name) + 1) % len(names)]
        self.set_theme(nxt)

    def _hotkey_anim(self):
        """Right-click on the header or F8: turn the animation on/off."""
        self.anim_var.set(not self.anim_var.get())
        self._toggle_anim()

    def _toggle_anim(self):
        save_settings(animate=bool(self.anim_var.get()))
        self._tick = 0.0
        self._start_anim()

    def _animate(self):
        self._anim_id = None
        if not self.anim_var.get():
            return
        self._phase = (self._phase + 0.004) % 1.0
        self._tick += 0.04
        self._step_bubbles()
        self._paint_header()
        self._paint_footer()
        self._anim_id = self.after(40, self._animate)

    def _set_icon(self):
        """Use getmirrova.ico as the window icon (Windows). Ignore if missing."""
        try:
            base = getattr(sys, "_MEIPASS", APP_DIR)  # _MEIPASS = inside the .exe
            for folder in (base, APP_DIR):
                icon = os.path.join(folder, "getmirrova.ico")
                if os.path.isfile(icon):
                    self.iconbitmap(bitmap=icon)  # pyright: ignore[reportUnknownMemberType]
                    break
        except Exception:
            pass

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def _build_ui(self):
        # --- Header banner ---
        self.header = tk.Canvas(self, height=76, highlightthickness=0, bg=self.t["bg"])
        self.header.pack(fill="x")
        # Animation on/off has no visible button: right-click the header, or press F8.
        self.header.bind("<Button-3>", lambda e: self._hotkey_anim())
        self.bind("<F8>", lambda e: self._hotkey_anim())
        self.bind("<F9>", lambda e: self._hotkey_theme())   # hidden: next theme
        self.header.bind("<Configure>", lambda e: self._draw_header(self.header, e.width))

        # --- Glow line at the bottom of the window (packed first so it stays at the bottom) ---
        self.footer = tk.Canvas(self, height=6, highlightthickness=0, bg=self.t["bg"])
        self.footer.pack(side="bottom", fill="x")
        self.footer.bind("<Configure>", lambda e: self._draw_footer(self.footer, e.width))

        # --- Device section ---
        dev = ttk.LabelFrame(self, text="1. Device")
        dev.pack(fill="x", padx=10, pady=5)

        row = ttk.Frame(dev)
        row.pack(fill="x", padx=8, pady=6)
        self.device_var = tk.StringVar()
        self.device_box = ttk.Combobox(row, textvariable=self.device_var, state="readonly")
        self.device_box.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Refresh", command=self.refresh_devices).pack(side="left", padx=(6, 0))

        wifi = ttk.Frame(dev)
        wifi.pack(fill="x", padx=8, pady=(0, 6))
        ttk.Label(wifi, text="Wi-Fi IP:").pack(side="left")
        self.ip_var = tk.StringVar()
        ttk.Entry(wifi, textvariable=self.ip_var, width=18).pack(side="left", padx=6)
        ttk.Button(wifi, text="Connect", command=self.connect_wifi).pack(side="left")
        ttk.Button(wifi, text="USB → Wi-Fi", command=self.usb_to_wifi).pack(side="left", padx=6)

        # --- Video section ---
        vid = ttk.LabelFrame(self, text="2. Video")
        vid.pack(fill="x", padx=10, pady=5)

        grid = ttk.Frame(vid)
        grid.pack(fill="x", padx=8, pady=6)

        ttk.Label(grid, text="Max size (px):").grid(row=0, column=0, sticky="w")
        self.size_var = tk.StringVar(value="1024")
        ttk.Combobox(
            grid, textvariable=self.size_var, width=10,
            values=["Original", "480", "720", "1024", "1280", "1920"],
        ).grid(row=0, column=1, padx=6, pady=3, sticky="w")

        ttk.Label(grid, text="Bit rate (Mbps):").grid(row=0, column=2, sticky="w", padx=(12, 0))
        self.bitrate_var = tk.StringVar(value="8")
        ttk.Combobox(
            grid, textvariable=self.bitrate_var, width=8,
            values=["2", "4", "8", "12", "16", "24"],
        ).grid(row=0, column=3, padx=6, pady=3, sticky="w")

        ttk.Label(grid, text="Max FPS:").grid(row=1, column=0, sticky="w")
        self.fps_var = tk.StringVar(value="60")
        ttk.Combobox(
            grid, textvariable=self.fps_var, width=10,
            values=["15", "30", "45", "60", "90", "120"],
        ).grid(row=1, column=1, padx=6, pady=3, sticky="w")

        ttk.Label(grid, text="Codec:").grid(row=1, column=2, sticky="w", padx=(12, 0))
        self.codec_var = tk.StringVar(value="h264")
        ttk.Combobox(
            grid, textvariable=self.codec_var, width=8, state="readonly",
            values=["h264", "h265", "av1"],
        ).grid(row=1, column=3, padx=6, pady=3, sticky="w")

        # --- Options section ---
        opt = ttk.LabelFrame(self, text="3. Options")
        opt.pack(fill="x", padx=10, pady=5)

        self.opts = {
            "audio": tk.BooleanVar(value=True),
            "control": tk.BooleanVar(value=True),
            "stay_awake": tk.BooleanVar(value=False),
            "screen_off": tk.BooleanVar(value=False),
            "touches": tk.BooleanVar(value=False),
            "on_top": tk.BooleanVar(value=False),
            "fullscreen": tk.BooleanVar(value=False),
            "borderless": tk.BooleanVar(value=False),
        }
        labels = [
            ("audio", "Forward audio"),
            ("control", "Allow mouse / keyboard control"),
            ("stay_awake", "Keep device awake"),
            ("screen_off", "Turn phone screen off"),
            ("touches", "Show touches"),
            ("on_top", "Window always on top"),
            ("fullscreen", "Start fullscreen"),
            ("borderless", "Borderless window"),
        ]
        og = ttk.Frame(opt)
        og.pack(fill="x", padx=8, pady=6)
        for i, (key, text) in enumerate(labels):
            ttk.Checkbutton(og, text=text, variable=self.opts[key]).grid(
                row=i // 2, column=i % 2, sticky="w", padx=4, pady=2
            )
        og.columnconfigure(0, weight=1)
        og.columnconfigure(1, weight=1)

        # --- Recording section ---
        rec = ttk.LabelFrame(self, text="4. Recording (optional)")
        rec.pack(fill="x", padx=10, pady=5)

        rrow = ttk.Frame(rec)
        rrow.pack(fill="x", padx=8, pady=6)
        self.record_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(rrow, text="Record to file", variable=self.record_var).pack(side="left")
        self.record_path = tk.StringVar()
        ttk.Entry(rrow, textvariable=self.record_path).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(rrow, text="Browse", command=self.browse_record).pack(side="left")

        # --- Buttons ---
        btns = ttk.Frame(self)
        btns.pack(fill="x", padx=10, pady=5)
        self.start_btn = ttk.Button(btns, text="▶  Start mirroring", command=self.start, style="Accent.TButton")
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.stop_btn = ttk.Button(btns, text="■  Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True, padx=(4, 0))

        # --- Log ---
        logf = ttk.LabelFrame(self, text="Log")
        logf.pack(fill="both", expand=True, padx=10, pady=5)
        self.log = tk.Text(logf, height=8, state="disabled", wrap="word",
                           bg=self.t["log_bg"], fg=self.t["log_fg"], insertbackground=self.t["log_fg"],
                           relief="flat", highlightthickness=1,
                           highlightbackground=self.t["line"], highlightcolor=self.t["line"],
                           font=("Consolas", 10), padx=8, pady=6)
        scroll = ttk.Scrollbar(logf, command=self._scroll_log)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
        scroll.pack(side="right", fill="y", pady=6, padx=(0, 6))

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _scroll_log(self, *args: str) -> None:
        self.log.yview(*args)  # type: ignore[reportUnknownMemberType]

    def write_log(self, text: str) -> None:
        """Safely add a line to the log box (can be called from any thread)."""
        def _add():
            self.log.configure(state="normal")
            self.log.insert("end", text + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.after(0, _add)

    def _check_tools(self):
        if not self.scrcpy or not self.adb:
            missing: list[str] = []
            if not self.scrcpy:
                missing.append("Getmirrova core")
            if not self.adb:
                missing.append("adb")
            hint = "Add the Getmirrova core folder to PATH, or set GETMIRROVA_FOLDER at the top of app.py."
            self.write_log("Missing: " + ", ".join(missing))
            if os.name == "nt":
                self.offer_download()
            else:
                self.write_log(hint)
                messagebox.showwarning(
                    "Tools not found",
                    "Could not find: " + ", ".join(missing) + "\n\n" + hint,
                )
        else:
            self.write_log("Getmirrova core: " + self.scrcpy)
            self.write_log("Getmirrova bridge: " + self.adb)

    def offer_download(self):
        """Ask the user, then download the core files automatically."""
        ok = messagebox.askyesno(
            "Getmirrova core files needed",
            "Getmirrova needs its core files (about 30 MB) to work.\n\n"
            "Download them now? (internet needed)",
        )
        if not ok:
            self.write_log("Core files not installed. Restart the app to try again.")
            return
        self.write_log("Downloading core files, please wait ...")

        def worker():
            try:
                download_core(self.write_log)
            except Exception as e:
                self.write_log("Download failed: " + str(e))
                self.after(0, lambda: messagebox.showerror(
                    "Download failed",
                    str(e) + "\n\nCheck your internet, or download scrcpy manually and put it in the 'core' folder.",
                ))
                return
            self.after(0, self._after_download)

        threading.Thread(target=worker, daemon=True).start()

    def _after_download(self):
        self.scrcpy = find_tool("scrcpy")
        self.adb = find_tool("adb")
        if self.scrcpy and self.adb:
            self.write_log("Done! Getmirrova core: " + self.scrcpy)
            self.write_log("Getmirrova bridge: " + self.adb)
            self.refresh_devices()
        else:
            self.write_log("Files were downloaded but could not be found. Check the 'core' folder.")

    def browse_record(self):
        name = "getmirrova_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".mp4"
        path = filedialog.asksaveasfilename(
            defaultextension=".mp4",
            initialfile=name,
            filetypes=[("MP4 video", "*.mp4"), ("MKV video", "*.mkv")],
        )
        if path:
            self.record_path.set(path)
            self.record_var.set(True)

    # ------------------------------------------------------------------
    # Devices
    # ------------------------------------------------------------------
    def refresh_devices(self):
        if not self.adb:
            return
        _, out = run_cmd([self.adb, "devices"])
        devices: list[str] = []
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                devices.append(parts[0])
        self.device_box["values"] = devices
        if devices:
            if self.device_var.get() not in devices:
                self.device_var.set(devices[0])
            self.write_log("Devices found: " + ", ".join(devices))
        else:
            self.device_var.set("")
            self.write_log("No devices found. Connect by USB and allow USB debugging.")

    def usb_to_wifi(self):
        """Switch a USB-connected phone to Wi-Fi mode and connect to it."""
        if not self.adb:
            return
        adb = self.adb
        serial = self.device_var.get()
        if not serial:
            messagebox.showinfo("No device", "Connect your phone by USB first.")
            return

        def worker():
            self.write_log("Looking up phone's Wi-Fi IP...")
            _, out = run_cmd([adb, "-s", serial, "shell", "ip", "route"])
            ip = None
            for line in out.splitlines():
                if "wlan" in line and "src" in line:
                    parts = line.split()
                    ip = parts[parts.index("src") + 1]
                    break
            if not ip:
                self.write_log("Could not find Wi-Fi IP. Is the phone on Wi-Fi?")
                return
            self.write_log("Phone IP: " + ip)
            run_cmd([adb, "-s", serial, "tcpip", "5555"])
            _, out = run_cmd([adb, "connect", ip + ":5555"])
            self.write_log(out)
            self.after(0, lambda: self.ip_var.set(ip))
            self.after(0, self.refresh_devices)
            self.write_log("You can now unplug the USB cable.")

        threading.Thread(target=worker, daemon=True).start()

    def connect_wifi(self):
        if not self.adb:
            return
        adb = self.adb
        ip = self.ip_var.get().strip()
        if not ip:
            messagebox.showinfo("IP needed", "Type the phone's IP address first.")
            return
        if ":" not in ip:
            ip += ":5555"

        def worker():
            _, out = run_cmd([adb, "connect", ip])
            self.write_log(out)
            self.after(0, self.refresh_devices)

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Start / stop Getmirrova
    # ------------------------------------------------------------------
    def build_command(self) -> list[str]:
        assert self.scrcpy is not None
        cmd = [self.scrcpy]

        serial = self.device_var.get()
        if serial:
            cmd += ["--serial", serial]

        size = self.size_var.get().strip()
        if size and size.lower() != "original":
            cmd += ["--max-size", size]

        bitrate = self.bitrate_var.get().strip()
        if bitrate:
            cmd += ["--video-bit-rate", bitrate + "M"]

        fps = self.fps_var.get().strip()
        if fps:
            cmd += ["--max-fps", fps]

        cmd += ["--video-codec", self.codec_var.get()]

        if not self.opts["audio"].get():
            cmd.append("--no-audio")
        if not self.opts["control"].get():
            cmd.append("--no-control")
        if self.opts["stay_awake"].get():
            cmd.append("--stay-awake")
        if self.opts["screen_off"].get():
            cmd.append("--turn-screen-off")
        if self.opts["touches"].get():
            cmd.append("--show-touches")
        if self.opts["on_top"].get():
            cmd.append("--always-on-top")
        if self.opts["fullscreen"].get():
            cmd.append("--fullscreen")
        if self.opts["borderless"].get():
            cmd.append("--window-borderless")

        if self.record_var.get():
            path = self.record_path.get().strip()
            if not path:
                path = os.path.join(
                    os.path.expanduser("~"),
                    "getmirrova_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".mp4",
                )
                self.record_path.set(path)
            cmd += ["--record", path]

        return cmd

    def start(self):
        if not self.scrcpy:
            if os.name == "nt":
                self.offer_download()
            else:
                messagebox.showerror("Getmirrova core missing", "Getmirrova core was not found. See the log.")
            return
        if self.process and self.process.poll() is None:
            messagebox.showinfo("Already running", "Getmirrova is already running.")
            return
        if not self.device_var.get():
            self.refresh_devices()
            if not self.device_var.get():
                messagebox.showinfo("No device", "No device found. Connect your phone first.")
                return

        cmd = self.build_command()
        self.write_log("Getmirrova started: " + " ".join(cmd))

        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception as e:
            messagebox.showerror("Could not start", str(e))
            return

        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        threading.Thread(target=self._watch_process, daemon=True).start()

    def _watch_process(self):
        """Read Getmirrova's output and update the buttons when it exits."""
        proc = self.process
        if proc is None:
            return
        if proc.stdout is not None:
            for line in proc.stdout:
                self.write_log(line.rstrip())
        proc.wait()
        self.write_log("Getmirrova stopped (exit code " + str(proc.returncode) + ").")
        self.after(0, self._reset_buttons)

    def _reset_buttons(self):
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()

    def on_close(self):
        self._stop_anim()
        self.stop()
        self.destroy()


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        print("Please use Python 3.10 or newer.")
        sys.exit(1)
    GetmirrovaApp().mainloop()