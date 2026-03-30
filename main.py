"""
GhostClick — Tor Browser Intelligent URL Automation System

Entry point: bootstraps config + logging, then launches the Tkinter GUI.
The GUI wires together TorBrowserController, URLBarDetector, and SafeAutomation.
"""

import sys
import threading
import time

try:
    import tkinter as tk
    from tkinter import ttk
    TKINTER_AVAILABLE = True
except ImportError:
    TKINTER_AVAILABLE = False

from version import FULL_TITLE, WINDOW_TITLE, BANNER_LINE, APP_NAME, APP_TAGLINE
from config import load_config
from logger import setup_logging, get_logger
from exceptions import (
    AutomationError,
    URLBarNotFoundError,
    WindowLostError,
    MaxRetriesExceededError,
)

log = get_logger(__name__)

try:
    import pyautogui
    pyautogui.FAILSAFE = False
    pyautogui.PAUSE = 0.05
    PYAUTOGUI_AVAILABLE = True
except (ImportError, Exception):
    PYAUTOGUI_AVAILABLE = False
    pyautogui = None


THEMES = {
    "dark": {
        "bg": "#1a1a2e",
        "fg": "#eaeaea",
        "accent": "#0f3460",
        "button_bg": "#e94560",
        "button_fg": "#ffffff",
        "button_stop": "#16213e",
        "button_restart": "#ff9800",
        "card_bg": "#16213e",
        "success": "#00d9ff",
        "border": "#0f3460",
        "entry_bg": "#0f3460",
        "entry_fg": "#ffffff",
    },
    "light": {
        "bg": "#f5f5f5",
        "fg": "#333333",
        "accent": "#e8e8e8",
        "button_bg": "#4a90d9",
        "button_fg": "#ffffff",
        "button_stop": "#dc3545",
        "button_restart": "#ff9800",
        "card_bg": "#ffffff",
        "success": "#28a745",
        "border": "#dddddd",
        "entry_bg": "#ffffff",
        "entry_fg": "#333333",
    },
}


class AutoClickerApp:
    """Main Tkinter application window."""

    def __init__(self, root: "tk.Tk", cfg) -> None:
        self.root = root
        self.cfg = cfg
        self.root.title(WINDOW_TITLE)

        self.running = False
        self.thread = None
        self.keepalive_thread = None
        self.current_theme = "dark"
        self.consecutive_failures = 0

        self.card_frames: list = []
        self.all_labels: list = []
        self.all_entries: list = []

        self._setup_variables()
        self._setup_ui()
        self._apply_theme()
        self._on_mode_change()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_variables(self) -> None:
        c = self.cfg
        self.target_url = tk.StringVar(value=c.target_url)
        self.addr_x = tk.StringVar(value=str(c.addr_x))
        self.addr_y = tk.StringVar(value=str(c.addr_y))
        self.click2_x = tk.StringVar(value=str(c.click2_x))
        self.click2_y = tk.StringVar(value=str(c.click2_y))
        self.icon_x = tk.StringVar(value=str(c.icon_x))
        self.icon_y = tk.StringVar(value=str(c.icon_y))
        self.paste_delay = tk.StringVar(value=str(c.paste_delay))
        self.page_load_wait = tk.StringVar(value=str(c.page_load_wait))
        self.stay_after_load = tk.StringVar(value=str(c.stay_after_load))
        self.after_click2_wait = tk.StringVar(value=str(c.after_click2_wait))
        self.after_icon_wait = tk.StringVar(value=str(c.after_icon_wait))
        self.loop_delay = tk.StringVar(value=str(c.loop_delay))
        self.detection_confidence = tk.StringVar(value=str(c.detection_confidence))
        self.max_retries = tk.StringVar(value=str(c.max_retries))
        self.use_image_detection = tk.BooleanVar(value=True)
        self.use_new_circuit = tk.BooleanVar(value=True)
        self.use_new_identity = tk.BooleanVar(value=False)

        self.automation_mode = tk.StringVar(value=c.automation_mode)
        self.tor_binary_path = tk.StringVar(value=c.tor_binary_path)
        self.geckodriver_path = tk.StringVar(value=c.geckodriver_path)
        self.tor_control_port = tk.StringVar(value=str(c.tor_control_port))
        self.tor_control_password = tk.StringVar(value=c.tor_control_password)
        self.attach_to_existing = tk.BooleanVar(value=True)

        self.automation_mode.trace_add("write", self._on_mode_change)

    def _on_mode_change(self, *_) -> None:
        """Show/hide coordinates card based on selected automation mode."""
        if not hasattr(self, "coords_card"):
            return
        if self.automation_mode.get() == "selenium":
            self.coords_card.pack_forget()
        else:
            self.coords_card.pack(fill=tk.X, pady=(0, 6),
                                  before=self._tor_card)

    def _get_theme(self) -> dict:
        return THEMES[self.current_theme]

    def _toggle_theme(self) -> None:
        self.current_theme = "light" if self.current_theme == "dark" else "dark"
        self._apply_theme()

    def _apply_theme(self) -> None:
        t = self._get_theme()
        self.root.configure(bg=t["bg"])
        if hasattr(self, "main_frame"):
            self.main_frame.configure(bg=t["bg"])
        if hasattr(self, "_canvas"):
            self._canvas.configure(bg=t["bg"])
        if hasattr(self, "scroll_frame"):
            self.scroll_frame.configure(bg=t["bg"])
        self.title_label.configure(bg=t["bg"], fg=t["success"])
        self.subtitle_label.configure(bg=t["bg"], fg=t["fg"])
        for f in self.card_frames:
            f.configure(bg=t["card_bg"], highlightbackground=t["border"], highlightthickness=1)
        for lbl in self.all_labels:
            lbl.configure(bg=t["card_bg"], fg=t["fg"])
        for ent in self.all_entries:
            ent.configure(bg=t["entry_bg"], fg=t["entry_fg"], insertbackground=t["entry_fg"])
        self.status_label.configure(bg=t["bg"], fg=t["success"])
        self.loop_label.configure(bg=t["bg"], fg=t["fg"])
        self.failures_label.configure(bg=t["bg"], fg=t["fg"])
        self.start_btn.configure(bg=t["button_bg"], fg=t["button_fg"], activebackground=t["accent"])
        self.stop_btn.configure(bg=t["button_stop"], fg=t["button_fg"], activebackground=t["accent"])
        self.restart_btn.configure(bg=t["button_restart"], fg=t["button_fg"], activebackground=t["accent"])
        self.theme_btn.configure(bg=t["accent"], fg=t["fg"])
        self.btn_frame.configure(bg=t["bg"])

    def _create_card(self, title: str) -> "tk.Frame":
        t = self._get_theme()
        frame = tk.Frame(self.scroll_frame, bg=t["card_bg"], pady=8, padx=10,
                         highlightbackground=t["border"], highlightthickness=1)
        frame.pack(fill=tk.X, pady=(0, 6))
        self.card_frames.append(frame)

        lbl = tk.Label(frame, text=title, font=("Segoe UI", 8, "bold"),
                       bg=t["card_bg"], fg=t["fg"])
        lbl.pack(anchor=tk.W, pady=(0, 4))
        self.all_labels.append(lbl)
        return frame

    def _create_coord_row(self, parent: "tk.Frame", label_text: str,
                          x_var, y_var) -> None:
        """Row with label, X entry, Y entry, and a Capture button."""
        t = self._get_theme()
        row = tk.Frame(parent, bg=t["card_bg"])
        row.pack(fill=tk.X, pady=2)

        lbl = tk.Label(row, text=label_text, font=("Segoe UI", 9),
                       bg=t["card_bg"], fg=t["fg"], width=13, anchor="w")
        lbl.pack(side=tk.LEFT)
        self.all_labels.append(lbl)

        x_lbl = tk.Label(row, text="X:", font=("Segoe UI", 8),
                         bg=t["card_bg"], fg=t["fg"])
        x_lbl.pack(side=tk.LEFT)
        self.all_labels.append(x_lbl)

        x_ent = tk.Entry(row, textvariable=x_var, font=("Consolas", 9),
                         width=5, bd=1, relief="solid")
        x_ent.pack(side=tk.LEFT, padx=(1, 4))
        self.all_entries.append(x_ent)

        y_lbl = tk.Label(row, text="Y:", font=("Segoe UI", 8),
                         bg=t["card_bg"], fg=t["fg"])
        y_lbl.pack(side=tk.LEFT)
        self.all_labels.append(y_lbl)

        y_ent = tk.Entry(row, textvariable=y_var, font=("Consolas", 9),
                         width=5, bd=1, relief="solid")
        y_ent.pack(side=tk.LEFT, padx=(1, 4))
        self.all_entries.append(y_ent)

        cap_btn = tk.Button(
            row, text="📍", font=("Segoe UI", 9), bd=0, padx=4,
            cursor="hand2", bg=t["accent"], fg=t["fg"],
            command=lambda xv=x_var, yv=y_var, lb=label_text:
                self._capture_coord(xv, yv, lb)
        )
        cap_btn.pack(side=tk.RIGHT)

    def _capture_coord(self, x_var, y_var, label: str, countdown: int = 3) -> None:
        """Minimize window, count down, then snap mouse position into x_var/y_var."""
        if countdown == 3:
            if not PYAUTOGUI_AVAILABLE:
                self.status_var.set("Cannot capture — pyautogui not installed")
                return
            self.root.iconify()

        if countdown > 0:
            self.status_var.set(f"Hover over '{label}' … {countdown}")
            self.root.after(1000, lambda: self._capture_coord(x_var, y_var, label, countdown - 1))
            return

        try:
            x, y = pyautogui.position()
            x_var.set(str(x))
            y_var.set(str(y))
            log.info("Captured %s → (%d, %d)", label, x, y)
        except Exception as exc:
            log.error("Coordinate capture failed: %s", exc)

        self.root.deiconify()
        self.status_var.set(f"Captured {label}: ({x_var.get()}, {y_var.get()})")

    def _capture_template(self, theme: str = "dark", countdown: int = 5) -> None:
        """Minimize window, count down, then capture URL bar region around mouse cursor and save as template."""
        from pathlib import Path
        try:
            from PIL import Image as _Image
            _pil_ok = True
        except ImportError:
            _pil_ok = False

        if countdown == 5:
            if not PYAUTOGUI_AVAILABLE:
                self.status_var.set("Cannot capture — pyautogui not installed")
                return
            if not _pil_ok:
                self.status_var.set("Cannot capture — Pillow not installed")
                return
            self.root.iconify()

        if countdown > 0:
            self.status_var.set(
                f"Hover mouse over URL bar ({theme} theme) … capturing in {countdown}s"
            )
            self.root.after(1000, lambda: self._capture_template(theme, countdown - 1))
            return

        try:
            mx, my = pyautogui.position()
            capture_w, capture_h = 420, 32
            left = max(0, mx - capture_w // 2)
            top = max(0, my - capture_h // 2)
            screenshot = pyautogui.screenshot(region=(left, top, capture_w, capture_h))
            Path("./templates").mkdir(exist_ok=True)
            out_path = f"./templates/url_bar_{theme}.png"
            screenshot.save(out_path)
            log.info("Template saved: %s  (region: %d,%d  %dx%d)", out_path, left, top, capture_w, capture_h)
            self.root.deiconify()
            self.use_image_detection.set(True)
            self.status_var.set(
                f"✓ Template saved ({theme}): {out_path} — Image Detection enabled"
            )
            if theme == "dark":
                import tkinter.messagebox as mb
                if mb.askyesno(
                    "Light Theme Template",
                    "Dark template saved!\n\n"
                    "Do you want to also capture the light theme template?\n"
                    "(Switch Tor Browser to light theme, then click Yes)"
                ):
                    self._capture_template("light", 5)
        except Exception as exc:
            log.error("Template capture failed: %s", exc)
            self.root.deiconify()
            self.status_var.set(f"Template capture failed: {exc}")

    def _capture_new_identity_btn(self, countdown: int = 5) -> None:
        """Capture a small screenshot of the New Identity button icon as a detection template."""
        from pathlib import Path
        try:
            from PIL import Image as _Image
            _pil_ok = True
        except ImportError:
            _pil_ok = False

        if countdown == 5:
            if not PYAUTOGUI_AVAILABLE:
                self.status_var.set("Cannot capture — pyautogui not installed")
                return
            if not _pil_ok:
                self.status_var.set("Cannot capture — Pillow not installed")
                return
            self.root.iconify()

        if countdown > 0:
            self.status_var.set(
                f"Hover mouse over New Identity (broom) icon … capturing in {countdown}s"
            )
            self.root.after(1000, lambda: self._capture_new_identity_btn(countdown - 1))
            return

        try:
            mx, my = pyautogui.position()
            # Small region — just the button icon (50×50)
            cap_w, cap_h = 50, 50
            left = max(0, mx - cap_w // 2)
            top  = max(0, my - cap_h // 2)
            screenshot = pyautogui.screenshot(region=(left, top, cap_w, cap_h))
            Path("./templates").mkdir(exist_ok=True)
            out_path = "./templates/new_identity_btn.png"
            screenshot.save(out_path)
            log.info("New Identity template saved: %s  (region: %d,%d  %dx%d)",
                     out_path, left, top, cap_w, cap_h)
            self.root.deiconify()
            self.status_var.set(f"✓ New Identity button template saved: {out_path}")
        except Exception as exc:
            log.error("New Identity template capture failed: %s", exc)
            self.root.deiconify()
            self.status_var.set(f"Capture failed: {exc}")

    def _create_path_row(self, parent: "tk.Frame", label_text: str,
                         variable) -> None:
        """Full-width text entry for file paths."""
        t = self._get_theme()
        lbl = tk.Label(parent, text=label_text, font=("Segoe UI", 8),
                       bg=t["card_bg"], fg=t["fg"], anchor="w")
        lbl.pack(fill=tk.X, pady=(3, 0))
        self.all_labels.append(lbl)
        ent = tk.Entry(parent, textvariable=variable, font=("Consolas", 8),
                       bd=1, relief="solid")
        ent.pack(fill=tk.X, pady=(1, 2))
        self.all_entries.append(ent)

    def _create_checkbox_row(self, parent: "tk.Frame", label_text: str,
                              variable) -> None:
        t = self._get_theme()
        row = tk.Frame(parent, bg=t["card_bg"])
        row.pack(fill=tk.X, pady=2)
        lbl = tk.Label(row, text=label_text, font=("Segoe UI", 9),
                       bg=t["card_bg"], fg=t["fg"], width=24, anchor="w")
        lbl.pack(side=tk.LEFT)
        self.all_labels.append(lbl)
        chk = tk.Checkbutton(row, variable=variable,
                             bg=t["card_bg"], activebackground=t["card_bg"])
        chk.pack(side=tk.RIGHT, padx=5)

    def _create_input_row(self, parent: "tk.Frame", label_text: str,
                          variable, width: int = 8) -> None:
        t = self._get_theme()
        row = tk.Frame(parent, bg=t["card_bg"])
        row.pack(fill=tk.X, pady=2)
        lbl = tk.Label(row, text=label_text, font=("Segoe UI", 9),
                       bg=t["card_bg"], fg=t["fg"], width=18, anchor="w")
        lbl.pack(side=tk.LEFT)
        self.all_labels.append(lbl)
        ent = tk.Entry(row, textvariable=variable, font=("Consolas", 9),
                       width=width, bd=1, relief="solid")
        ent.pack(side=tk.RIGHT, padx=5)
        self.all_entries.append(ent)

    def _setup_ui(self) -> None:
        t = self._get_theme()

        screen_h = self.root.winfo_screenheight()
        win_h = min(580, int(screen_h * 0.82))
        self.root.geometry(f"460x{win_h}")
        self.root.resizable(True, True)
        self.root.minsize(400, 400)

        self.root.configure(bg=t["bg"])

        # ── FIXED TOP: header ──────────────────────────────────────────────
        header_frame = tk.Frame(self.root, bg=t["bg"])
        header_frame.pack(side=tk.TOP, fill=tk.X, padx=12, pady=(8, 0))

        self.title_label = tk.Label(
            header_frame, text=FULL_TITLE,
            font=("Segoe UI", 14, "bold"), bg=t["bg"], fg=t["success"]
        )
        self.title_label.pack(side=tk.LEFT)

        self.theme_btn = tk.Button(
            header_frame, text="Theme", command=self._toggle_theme,
            font=("Segoe UI", 8), bd=0, padx=8, pady=2, cursor="hand2"
        )
        self.theme_btn.pack(side=tk.RIGHT)

        self.subtitle_label = tk.Label(
            self.root, text=APP_TAGLINE,
            font=("Segoe UI", 8), bg=t["bg"], fg=t["fg"]
        )
        self.subtitle_label.pack(side=tk.TOP, anchor=tk.W, padx=12, pady=(1, 4))

        # ── FIXED BOTTOM: status + buttons ────────────────────────────────
        bottom_frame = tk.Frame(self.root, bg=t["bg"])
        bottom_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=12, pady=(4, 8))

        self.status_var = tk.StringVar(value="Ready")
        self.status_label = tk.Label(
            bottom_frame, textvariable=self.status_var,
            font=("Segoe UI", 10, "bold"), bg=t["bg"], fg=t["success"]
        )
        self.status_label.pack()

        stats_row = tk.Frame(bottom_frame, bg=t["bg"])
        stats_row.pack()

        self.loop_count_var = tk.StringVar(value="Loops: 0")
        self.loop_label = tk.Label(
            stats_row, textvariable=self.loop_count_var,
            font=("Segoe UI", 9), bg=t["bg"], fg=t["fg"]
        )
        self.loop_label.pack(side=tk.LEFT, padx=8)

        self.failures_var = tk.StringVar(value="Failures: 0")
        self.failures_label = tk.Label(
            stats_row, textvariable=self.failures_var,
            font=("Segoe UI", 9), bg=t["bg"], fg=t["fg"]
        )
        self.failures_label.pack(side=tk.LEFT, padx=8)

        self.btn_frame = tk.Frame(bottom_frame, bg=t["bg"])
        self.btn_frame.pack(pady=(6, 0))

        self.start_btn = tk.Button(
            self.btn_frame, text="START", command=self._start_automation,
            font=("Segoe UI", 9, "bold"), width=9, pady=5, bd=0, cursor="hand2"
        )
        self.start_btn.pack(side=tk.LEFT, padx=4)

        self.stop_btn = tk.Button(
            self.btn_frame, text="STOP", command=self._stop_automation,
            font=("Segoe UI", 9, "bold"), width=9, pady=5, bd=0,
            state=tk.DISABLED, cursor="hand2"
        )
        self.stop_btn.pack(side=tk.LEFT, padx=4)

        self.restart_btn = tk.Button(
            self.btn_frame, text="RESTART", command=self._restart_automation,
            font=("Segoe UI", 9, "bold"), width=9, pady=5, bd=0,
            state=tk.DISABLED, cursor="hand2"
        )
        self.restart_btn.pack(side=tk.LEFT, padx=4)

        if not PYAUTOGUI_AVAILABLE:
            warn_lbl = tk.Label(
                bottom_frame, text="pyautogui not installed — automation disabled",
                font=("Segoe UI", 8), fg="#ff6b6b", bg=t["bg"]
            )
            warn_lbl.pack(pady=(4, 0))
            self.start_btn.config(state=tk.DISABLED)

        # ── SCROLLABLE MIDDLE: all input cards ────────────────────────────
        self.main_frame = tk.Frame(self.root, bg=t["bg"])
        self.main_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=12)

        self._canvas = tk.Canvas(self.main_frame, bg=t["bg"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.main_frame, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.scroll_frame = tk.Frame(self._canvas, bg=t["bg"])
        self._canvas_window = self._canvas.create_window(
            (0, 0), window=self.scroll_frame, anchor="nw"
        )

        self.scroll_frame.bind(
            "<Configure>",
            lambda e: self._canvas.configure(scrollregion=self._canvas.bbox("all"))
        )
        self._canvas.bind(
            "<Configure>",
            lambda e: self._canvas.itemconfig(self._canvas_window, width=e.width)
        )

        self.root.bind_all(
            "<MouseWheel>",
            lambda e: self._canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        )

        # ── Cards inside scroll area ───────────────────────────────────────
        url_card = self._create_card("TARGET URL")
        url_ent = tk.Entry(url_card, textvariable=self.target_url,
                           font=("Consolas", 9), bd=1, relief="solid")
        url_ent.pack(fill=tk.X, pady=(0, 2))
        self.all_entries.append(url_ent)

        det_card = self._create_card("DETECTION SETTINGS")
        self._create_input_row(det_card, "Min Confidence:", self.detection_confidence, width=6)
        self._create_input_row(det_card, "Max Retries:", self.max_retries, width=6)

        det_row = tk.Frame(det_card, bg=t["card_bg"])
        det_row.pack(fill=tk.X, pady=2)
        det_lbl = tk.Label(det_row, text="Image Detection:", font=("Segoe UI", 9),
                           bg=t["card_bg"], fg=t["fg"], width=18, anchor="w")
        det_lbl.pack(side=tk.LEFT)
        self.all_labels.append(det_lbl)
        det_chk = tk.Checkbutton(det_row, variable=self.use_image_detection,
                                 bg=t["card_bg"], activebackground=t["card_bg"])
        det_chk.pack(side=tk.RIGHT, padx=5)

        tpl_row = tk.Frame(det_card, bg=t["card_bg"])
        tpl_row.pack(fill=tk.X, pady=(4, 2))
        tpl_info = tk.Label(
            tpl_row,
            text="📸 Auto-Capture Template:",
            font=("Segoe UI", 9),
            bg=t["card_bg"], fg=t["fg"], width=22, anchor="w",
        )
        tpl_info.pack(side=tk.LEFT)
        self.all_labels.append(tpl_info)
        tpl_btn = tk.Button(
            tpl_row,
            text="Capture  (5s)",
            font=("Segoe UI", 8),
            bd=0, padx=6, pady=2,
            cursor="hand2",
            bg=t["button_bg"], fg=t["button_fg"],
            command=self._capture_template,
        )
        tpl_btn.pack(side=tk.RIGHT, padx=4)
        tpl_hint = tk.Label(
            det_card,
            text="Hover mouse over Tor Browser URL bar, then click Capture",
            font=("Segoe UI", 7, "italic"),
            bg=t["card_bg"], fg=t["success"],
            anchor="w",
        )
        tpl_hint.pack(fill=tk.X, pady=(0, 4))
        self.all_labels.append(tpl_hint)

        # ── New Identity button template capture ──────────────────────────
        ni_row = tk.Frame(det_card, bg=t["card_bg"])
        ni_row.pack(fill=tk.X, pady=(4, 2))
        ni_lbl = tk.Label(
            ni_row,
            text="📸 New Identity Button:",
            font=("Segoe UI", 9),
            bg=t["card_bg"], fg=t["fg"], width=22, anchor="w",
        )
        ni_lbl.pack(side=tk.LEFT)
        self.all_labels.append(ni_lbl)
        ni_btn = tk.Button(
            ni_row,
            text="Capture  (5s)",
            font=("Segoe UI", 8),
            bd=0, padx=6, pady=2,
            cursor="hand2",
            bg=t["button_bg"], fg=t["button_fg"],
            command=self._capture_new_identity_btn,
        )
        ni_btn.pack(side=tk.RIGHT, padx=4)
        ni_hint = tk.Label(
            det_card,
            text="Hover mouse over the New Identity (broom) icon in Tor Browser toolbar, then click Capture",
            font=("Segoe UI", 7, "italic"),
            bg=t["card_bg"], fg=t["success"],
            anchor="w",
            wraplength=380,
        )
        ni_hint.pack(fill=tk.X, pady=(0, 4))
        self.all_labels.append(ni_hint)

        mode_card = self._create_card("AUTOMATION MODE")
        t2 = self._get_theme()

        mode_row = tk.Frame(mode_card, bg=t2["card_bg"])
        mode_row.pack(fill=tk.X, pady=2)
        mode_lbl = tk.Label(mode_row, text="Mode:", font=("Segoe UI", 9),
                            bg=t2["card_bg"], fg=t2["fg"], width=13, anchor="w")
        mode_lbl.pack(side=tk.LEFT)
        self.all_labels.append(mode_lbl)
        mode_menu = tk.OptionMenu(mode_row, self.automation_mode,
                                  "pyautogui", "selenium")
        mode_menu.config(font=("Segoe UI", 9), bd=0, pady=2,
                         bg=t2["entry_bg"], fg=t2["entry_fg"], highlightthickness=0)
        mode_menu["menu"].config(bg=t2["entry_bg"], fg=t2["entry_fg"])
        mode_menu.pack(side=tk.RIGHT, padx=4)

        info_lbl = tk.Label(
            mode_card,
            text="Selenium: background-safe (RDP minimize OK) — needs geckodriver",
            font=("Segoe UI", 7, "italic"), bg=t2["card_bg"], fg=t2["success"],
            wraplength=400, justify=tk.LEFT,
        )
        info_lbl.pack(anchor=tk.W, pady=(0, 4))
        self.all_labels.append(info_lbl)

        self._create_path_row(
            mode_card,
            "Tor Binary (e.g. C:\\Tor Browser\\Browser\\firefox.exe):",
            self.tor_binary_path,
        )
        self._create_path_row(
            mode_card,
            "Geckodriver path (e.g. C:\\tools\\geckodriver.exe):",
            self.geckodriver_path,
        )
        self._create_input_row(mode_card, "Control Port:", self.tor_control_port, width=6)
        self._create_input_row(mode_card, "Control Password:", self.tor_control_password, width=14)

        attach_row = tk.Frame(mode_card, bg=t2["card_bg"])
        attach_row.pack(fill=tk.X, pady=(6, 2))
        attach_lbl = tk.Label(
            attach_row, text="Use already-open Tor:", font=("Segoe UI", 9),
            bg=t2["card_bg"], fg=t2["fg"], width=22, anchor="w",
        )
        attach_lbl.pack(side=tk.LEFT)
        self.all_labels.append(attach_lbl)
        attach_chk = tk.Checkbutton(
            attach_row, variable=self.attach_to_existing,
            bg=t2["card_bg"], activebackground=t2["card_bg"],
        )
        attach_chk.pack(side=tk.RIGHT, padx=5)
        attach_hint = tk.Label(
            mode_card,
            text="☑ ON: open Tor via StartTorWithMarionette.bat, then click START — GhostClick will attach\n"
                 "☐ OFF: GhostClick launches & manages Tor Browser itself",
            font=("Segoe UI", 7, "italic"), bg=t2["card_bg"], fg=t2["success"],
            justify=tk.LEFT, anchor="w",
        )
        attach_hint.pack(fill=tk.X, pady=(0, 4))
        self.all_labels.append(attach_hint)

        self.coords_card = self._create_card("FALLBACK COORDINATES  (📍 = auto-capture)")
        self._create_coord_row(self.coords_card, "Address Bar:", self.addr_x, self.addr_y)
        self._create_coord_row(self.coords_card, "Click2:", self.click2_x, self.click2_y)
        self._create_coord_row(self.coords_card, "Icon:", self.icon_x, self.icon_y)

        self._tor_card = self._create_card("TOR ACTIONS (after each loop)")
        self._create_checkbox_row(self._tor_card, "New Circuit (Ctrl+Shift+L):", self.use_new_circuit)
        self._create_checkbox_row(self._tor_card, "New Identity (Ctrl+Shift+U):", self.use_new_identity)

        timing_card = self._create_card("TIMING (seconds)")
        self._create_input_row(timing_card, "Paste Delay:", self.paste_delay)
        self._create_input_row(timing_card, "Page Load Wait:", self.page_load_wait)
        self._create_input_row(timing_card, "Stay After Load:", self.stay_after_load)
        self._create_input_row(timing_card, "After Click2 Wait:", self.after_click2_wait)
        self._create_input_row(timing_card, "After Icon Wait:", self.after_icon_wait)
        self._create_input_row(timing_card, "Loop Delay:", self.loop_delay)

    def _get_values(self) -> dict | None:
        try:
            url = self.target_url.get().strip()
            if not url:
                self.status_var.set("Error: Target URL cannot be empty")
                log.error("URL is empty — aborting start")
                return None

            confidence = max(0.0, min(1.0, float(self.detection_confidence.get())))

            return {
                "url": url,
                "addr_x": int(self.addr_x.get()),
                "addr_y": int(self.addr_y.get()),
                "click2_x": int(self.click2_x.get()),
                "click2_y": int(self.click2_y.get()),
                "icon_x": int(self.icon_x.get()),
                "icon_y": int(self.icon_y.get()),
                "paste_delay": max(0.0, float(self.paste_delay.get())),
                "page_load_wait": max(0.0, float(self.page_load_wait.get())),
                "stay_after_load": max(0.0, float(self.stay_after_load.get())),
                "after_click2_wait": max(0.0, float(self.after_click2_wait.get())),
                "after_icon_wait": max(0.0, float(self.after_icon_wait.get())),
                "loop_delay": max(0.0, float(self.loop_delay.get())),
                "detection_confidence": confidence,
                "max_retries": max(1, int(self.max_retries.get())),
                "use_image_detection": self.use_image_detection.get(),
                "use_new_circuit": self.use_new_circuit.get(),
                "use_new_identity": self.use_new_identity.get(),
                "automation_mode": self.automation_mode.get(),
                "tor_binary_path": self.tor_binary_path.get().strip(),
                "geckodriver_path": self.geckodriver_path.get().strip(),
                "tor_control_port": max(1, int(self.tor_control_port.get())),
                "tor_control_password": self.tor_control_password.get(),
                "attach_to_existing": self.attach_to_existing.get(),
            }
        except ValueError as exc:
            log.error("Invalid GUI value: %s", exc)
            self.status_var.set("Error: Invalid numeric value")
            return None

    def _start_automation(self) -> None:
        if not PYAUTOGUI_AVAILABLE:
            self.status_var.set("Error: pyautogui missing")
            return

        values = self._get_values()
        if values is None:
            self.status_var.set("Error: Invalid values")
            return

        self.running = True
        self.consecutive_failures = 0
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.restart_btn.config(state=tk.NORMAL)
        self.status_var.set("Running...")

        self.thread = threading.Thread(target=self._automation_loop, args=(values,), daemon=True)
        self.thread.start()

        self.keepalive_thread = threading.Thread(target=self._keepalive_loop, daemon=True)
        self.keepalive_thread.start()

    def _on_close(self) -> None:
        """Clean shutdown: stop automation threads before destroying the window."""
        self.running = False
        self.root.after(200, self.root.destroy)

    def _stop_automation(self) -> None:
        self.running = False
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.restart_btn.config(state=tk.DISABLED)
        self.status_var.set("Stopped")
        log.info("Automation stopped by user")

    def _restart_automation(self) -> None:
        self.running = False
        self.status_var.set("Restarting...")
        self.loop_count_var.set("Loops: 0")
        self.failures_var.set("Failures: 0")
        self.root.after(600, self._do_restart)

    def _do_restart(self) -> None:
        main_alive = self.thread and self.thread.is_alive()
        keepalive_alive = self.keepalive_thread and self.keepalive_thread.is_alive()
        if main_alive or keepalive_alive:
            self.root.after(100, self._do_restart)
            return
        self._start_automation()

    def _update_status(self, msg: str) -> None:
        self.root.after(0, lambda: self.status_var.set(msg))

    def _automation_loop(self, v: dict) -> None:
        """Core automation loop — dispatches to Selenium or PyAutoGUI branch."""
        import copy
        cfg = copy.copy(self.cfg)
        cfg.addr_x = v["addr_x"]
        cfg.addr_y = v["addr_y"]
        cfg.paste_delay = v["paste_delay"]
        cfg.page_load_wait = v["page_load_wait"]
        cfg.stay_after_load = v["stay_after_load"]
        cfg.after_click2_wait = v["after_click2_wait"]
        cfg.after_icon_wait = v["after_icon_wait"]
        cfg.loop_delay = v["loop_delay"]
        cfg.detection_confidence = v["detection_confidence"]
        cfg.max_retries = v["max_retries"]
        cfg.automation_mode = v["automation_mode"]
        cfg.tor_binary_path = v["tor_binary_path"]
        cfg.geckodriver_path = v["geckodriver_path"]
        cfg.tor_control_port = v["tor_control_port"]
        cfg.tor_control_password = v["tor_control_password"]

        if v["automation_mode"] == "selenium":
            self._selenium_loop(v, cfg)
        else:
            self._pyautogui_loop(v, cfg)

    def _selenium_loop(self, v: dict, cfg) -> None:
        """
        Automation loop using Selenium WebDriver.
        Works with RDP minimized — no screen interaction required.
        """
        from selenium_controller import TorSeleniumController

        sel = TorSeleniumController(cfg)
        attach = v.get("attach_to_existing", True)

        if attach:
            self._update_status("Checking if Tor Browser session is attachable (port 2828)...")
        else:
            self._update_status("Launching a new Tor Browser via Selenium...")

        log.info("Selenium connect → binary=%s  gecko=%s  attach=%s",
                 cfg.tor_binary_path, cfg.geckodriver_path, attach)

        if not sel.connect(attach_if_running=attach):
            err = sel._last_error or "Unknown error — check logs/"
            self._update_status(f"Selenium Error: {err.splitlines()[0]}")
            log.error("Selenium connect failed:\n%s", err)
            self.root.after(0, self._stop_automation)
            return

        if sel._attached_to_existing:
            self._update_status("Attached to existing Tor Browser — starting automation")
            log.info("Skipping Tor connection wait — already connected browser")
        else:
            sel.wait_for_tor_connection(
                timeout=120,
                poll=2.0,
                status_callback=self._update_status,
                running_check=lambda: self.running,
            )

        if not self.running:
            sel.quit()
            return

        from checkpoint_handler import VercelCheckpointHandler
        checkpoint = VercelCheckpointHandler(
            driver=sel.driver,
            navigator_fn=sel.navigate,
            identity_fn=sel.new_identity,
        )

        loop_count = 0

        try:
            while self.running:
                try:
                    if self.consecutive_failures >= v["max_retries"]:
                        raise MaxRetriesExceededError(v["max_retries"])

                    if not sel.is_alive():
                        self._update_status("[Sel] Browser lost — reconnecting...")
                        if not sel.connect():
                            self._increment_failures()
                            self._interruptible_sleep(3)
                            continue

                    self._update_status("[Sel] Navigating to URL...")
                    if not sel.navigate(v["url"]):
                        self._increment_failures()
                        self._interruptible_sleep(2)
                        continue

                    self._update_status("[Sel] Page loading...")
                    self._interruptible_sleep(v["page_load_wait"])
                    if not self.running:
                        break

                    # ── Vercel / WAF checkpoint bypass ──────────────────────
                    if checkpoint.is_checkpoint():
                        bypassed = checkpoint.handle(
                            url=v["url"],
                            max_retries=3,
                            status_callback=self._update_status,
                            running_check=lambda: self.running,
                        )
                        if not bypassed:
                            self._increment_failures()
                            continue
                    # ────────────────────────────────────────────────────────

                    self._update_status("[Sel] Staying on page...")
                    self._interruptible_sleep(v["stay_after_load"])
                    if not self.running:
                        break

                    if v["use_new_circuit"]:
                        self._update_status("[Sel] New Circuit (NEWNYM)...")
                        sel.new_circuit()
                        log.info("New circuit requested via control port")
                        self._interruptible_sleep(1.5)
                        if not self.running:
                            break

                    if v["use_new_identity"]:
                        self._update_status("[Sel] New Identity...")
                        sel.new_identity()
                        log.info("New identity triggered (chrome context → PyAutoGUI → soft fallback)")
                        self._interruptible_sleep(2.0)
                        if not self.running:
                            break

                    loop_count += 1
                    self.consecutive_failures = 0
                    self.root.after(0, lambda c=loop_count: self.loop_count_var.set(f"Loops: {c}"))
                    self.root.after(0, lambda: self.failures_var.set(f"Failures: {self.consecutive_failures}"))

                    self._update_status("[Selenium] Waiting for next loop...")
                    self._interruptible_sleep(v["loop_delay"])

                except MaxRetriesExceededError as exc:
                    log.critical(str(exc))
                    self._update_status("ABORTED — too many failures")
                    self.root.after(0, self._stop_automation)
                    break
                except AutomationError as exc:
                    log.error("AutomationError: %s", exc)
                    self._increment_failures()
                    self._interruptible_sleep(2)
                except Exception as exc:
                    log.exception("Unexpected error in Selenium loop")
                    self.root.after(0, lambda e=str(exc): self.status_var.set(f"Error: {e}"))
                    self.root.after(0, self._stop_automation)
                    break
        finally:
            sel.quit()
            log.info("Selenium browser closed")

        self.root.after(0, self._stop_automation)

    def _pyautogui_loop(self, v: dict, cfg) -> None:
        """Original PyAutoGUI-based automation loop (requires visible session)."""
        from tor_controller import TorBrowserController
        from url_detector import URLBarDetector
        from safe_automation import SafeAutomation

        controller = TorBrowserController(cfg)
        detector = URLBarDetector(
            template_paths=cfg.url_bar_template_paths,
            confidence=v["detection_confidence"],
            debug_dir=cfg.debug_dir,
            config=cfg,
        )
        automation = SafeAutomation(cfg)

        loop_count = 0

        while self.running:
            try:
                if self.consecutive_failures >= v["max_retries"]:
                    raise MaxRetriesExceededError(v["max_retries"])

                self._update_status("Activating window...")
                try:
                    controller.activate_window()
                except WindowLostError as exc:
                    log.warning("Window lost: %s — retrying", exc)
                    self._increment_failures()
                    self._interruptible_sleep(2)
                    continue

                url_bar_coords = None
                if v["use_image_detection"]:
                    self._update_status("Detecting URL bar...")
                    try:
                        bounds = controller.get_window_bounds()
                        url_bar_coords = detector.wait_for_url_bar(
                            timeout=self.cfg.timeout_seconds,
                            retry_interval=self.cfg.retry_delay,
                            window_bounds=bounds,
                        )
                    except URLBarNotFoundError as exc:
                        log.error("URL bar detection failed: %s", exc)
                        self._increment_failures()
                        self._interruptible_sleep(3)
                        continue

                self._update_status("Pasting URL...")
                if not automation.safe_paste_url(v["url"], url_bar_coords):
                    self._increment_failures()
                    continue

                self._update_status("Loading page...")
                self._interruptible_sleep(v["page_load_wait"])
                if not self.running:
                    break

                self._update_status("Staying on page...")
                self._interruptible_sleep(v["stay_after_load"])
                if not self.running:
                    break

                self._update_status("Click2...")
                automation.safe_click(v["click2_x"], v["click2_y"])
                if not self.running:
                    break

                self._interruptible_sleep(v["after_click2_wait"])
                if not self.running:
                    break

                self._update_status("Clicking icon...")
                automation.safe_click(v["icon_x"], v["icon_y"])
                if not self.running:
                    break

                self._interruptible_sleep(v["after_icon_wait"])
                if not self.running:
                    break

                if v["use_new_circuit"]:
                    self._update_status("New Circuit (Ctrl+Shift+L)...")
                    automation.safe_hotkey("ctrl", "shift", "l")
                    log.info("New Circuit triggered")
                    self._interruptible_sleep(1.5)
                    if not self.running:
                        break

                if v["use_new_identity"]:
                    self._update_status("New Identity (Ctrl+Shift+U)...")
                    automation.safe_hotkey("ctrl", "shift", "u")
                    log.info("New Identity triggered")
                    # Tor Browser needs ~3s to fully reset after New Identity
                    self._interruptible_sleep(3.0)
                    if not self.running:
                        break

                if v["use_new_circuit"] or v["use_new_identity"]:
                    self._update_status("Restoring window size...")
                    # Extra buffer — let Tor Browser finish its reset animation
                    self._interruptible_sleep(1.5)
                    if not self.running:
                        break
                    controller.maximize_window()
                    if not self.running:
                        break

                loop_count += 1
                self.consecutive_failures = 0
                self.root.after(0, lambda c=loop_count: self.loop_count_var.set(f"Loops: {c}"))
                self.root.after(0, lambda: self.failures_var.set(f"Failures: {self.consecutive_failures}"))

                self._update_status("Waiting for next loop...")
                self._interruptible_sleep(v["loop_delay"])

            except MaxRetriesExceededError as exc:
                log.critical(str(exc))
                self._update_status("ABORTED — too many failures")
                self.root.after(0, self._stop_automation)
                break
            except AutomationError as exc:
                log.error("AutomationError: %s", exc)
                self._increment_failures()
                self._interruptible_sleep(2)
            except Exception as exc:
                log.exception("Unexpected error in automation loop")
                self.root.after(0, lambda e=str(exc): self.status_var.set(f"Error: {e}"))
                self.root.after(0, self._stop_automation)
                break

        self.root.after(0, self._stop_automation)

    def _increment_failures(self) -> None:
        self.consecutive_failures += 1
        self.root.after(0, lambda: self.failures_var.set(f"Failures: {self.consecutive_failures}"))

    def _interruptible_sleep(self, seconds: float) -> None:
        """Sleep in 0.1-second chunks so the loop can be interrupted."""
        end = time.time() + seconds
        while self.running and time.time() < end:
            time.sleep(0.1)

    def _keepalive_loop(self) -> None:
        """Prevent RDP throttling by nudging the mouse every 15 seconds."""
        from safe_automation import SafeAutomation
        sa = SafeAutomation(self.cfg)
        while self.running:
            sa.move_mouse_keepalive()
            for _ in range(75):
                if not self.running:
                    break
                time.sleep(0.2)


def print_info() -> None:
    print("=" * 60)
    print(BANNER_LINE)
    print("=" * 60)
    print()
    print("This is a Windows desktop application.")
    print("Install requirements: pip install -r requirements.txt")
    print("Run: python main.py")
    print()
    print("KEY UPGRADE over v1.7:")
    print("  • Image-based URL bar detection (OpenCV)")
    print("  • Exponential backoff retry logic")
    print("  • Safety gate — ZERO pastes without URL bar confirmation")
    print("  • Window management & auto-restoration")
    print("  • Timestamped debug screenshots on failures")
    print("  • Comprehensive logging to logs/ directory")
    print()
    print("BUILD EXE: pyinstaller --onefile --windowed main.py")
    print("=" * 60)


def main() -> None:
    cfg = load_config()
    log = setup_logging(cfg.log_level, cfg.log_dir)
    log.info("Starting %s", FULL_TITLE)

    if not TKINTER_AVAILABLE:
        print_info()
        sys.exit(0)

    root = tk.Tk()
    app = AutoClickerApp(root, cfg)
    root.mainloop()


if __name__ == "__main__":
    main()
