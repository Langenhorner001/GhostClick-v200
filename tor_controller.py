"""
TorBrowserController — window detection, activation, and restoration.

State machine states (managed externally via BrowserState enum):
  IDLE → LOCATING_WINDOW → ACTIVATING → DETECTING_URL_BAR → READY
"""

import time
from enum import Enum, auto
from typing import Optional

from logger import get_logger
from exceptions import WindowLostError

log = get_logger(__name__)


class BrowserState(Enum):
    IDLE = auto()
    LOCATING_WINDOW = auto()
    ACTIVATING = auto()
    DETECTING_URL_BAR = auto()
    READY = auto()
    PASTING = auto()
    VERIFYING = auto()
    SUCCESS = auto()
    FAILURE = auto()


try:
    import pygetwindow as gw
    PYGETWINDOW_AVAILABLE = True
except (ImportError, NotImplementedError):
    PYGETWINDOW_AVAILABLE = False
    gw = None
    log.warning("pygetwindow not available — window management will be limited")

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    log.warning("psutil not installed — process detection disabled")

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except (ImportError, Exception):
    PYAUTOGUI_AVAILABLE = False
    pyautogui = None


class TorBrowserController:
    """
    Manages Tor Browser window lifecycle: location, activation, and restoration.

    Example usage::

        ctrl = TorBrowserController(config)
        if ctrl.activate_window():
            # window is ready for URL bar detection
            ...
    """

    def __init__(self, config) -> None:
        self.config = config
        self.state: BrowserState = BrowserState.IDLE
        self._window = None

    def is_process_running(self) -> bool:
        """
        Check whether a Tor Browser process is currently active.

        Returns:
            True if a matching process is found, False otherwise.
        """
        if not PSUTIL_AVAILABLE:
            log.debug("psutil unavailable — skipping process check")
            return True

        targets = {"firefox.exe", "firefox", "tor browser"}
        for proc in psutil.process_iter(["name"]):
            try:
                name = (proc.info["name"] or "").lower()
                if any(t in name for t in targets):
                    log.debug("Tor Browser process found: %s", proc.info["name"])
                    return True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        log.warning("No Tor Browser process detected")
        return False

    def locate_window(self) -> bool:
        """
        Search for the Tor Browser window by title.

        Returns:
            True if found and stored internally, False otherwise.
        """
        self.state = BrowserState.LOCATING_WINDOW

        if not PYGETWINDOW_AVAILABLE:
            log.warning("pygetwindow unavailable — assuming window exists")
            return True

        title = self.config.tor_window_title
        windows = gw.getWindowsWithTitle(title)
        if not windows:
            log.warning("No window matching title '%s' found", title)
            self._window = None
            return False

        self._window = windows[0]
        log.info("Located window: '%s' (hwnd=%s)", self._window.title, getattr(self._window, "_hWnd", "N/A"))
        return True

    def restore_window(self) -> bool:
        """
        Restore the window if it is minimized or otherwise hidden.

        Returns:
            True on success, False if the window cannot be reached.
        """
        if self._window is None:
            if not self.locate_window():
                return False

        try:
            if self._window.isMinimized:
                log.info("Window is minimized — restoring")
                self._window.restore()
                time.sleep(0.5)
            log.debug("Window restore complete")
            return True
        except Exception as exc:
            log.error("restore_window failed: %s", exc)
            return False

    def activate_window(self) -> bool:
        """
        Full activation sequence: locate → restore → bring to front → verify focus.

        Returns:
            True if the window is now active and focused, False otherwise.

        Raises:
            WindowLostError: If the window cannot be located at all.
        """
        self.state = BrowserState.ACTIVATING
        log.info("Activating Tor Browser window...")

        if not self.locate_window():
            raise WindowLostError(self.config.tor_window_title)

        self.restore_window()

        if PYGETWINDOW_AVAILABLE and self._window:
            try:
                self._window.activate()
                time.sleep(0.5)
            except Exception as exc:
                log.warning("window.activate() raised: %s", exc)

        active = self._verify_focus()
        if active:
            self.state = BrowserState.DETECTING_URL_BAR
            log.info("Window activation successful")
        else:
            log.warning("Window activation could not be verified")

        return active

    def _verify_focus(self) -> bool:
        """Return True if the active window appears to be Tor Browser."""
        if not PYGETWINDOW_AVAILABLE:
            return True
        try:
            active = gw.getActiveWindow()
            if active is None:
                return False
            title = (active.title or "").lower()
            target = self.config.tor_window_title.lower()
            return target in title
        except Exception as exc:
            log.debug("_verify_focus error: %s", exc)
            return False

    def get_window_bounds(self) -> Optional[dict]:
        """
        Return the bounding box of the located window.

        Returns:
            Dict with keys left, top, width, height; or None if unavailable.
        """
        if self._window is None:
            return None
        try:
            return {
                "left": self._window.left,
                "top": self._window.top,
                "width": self._window.width,
                "height": self._window.height,
            }
        except Exception as exc:
            log.debug("get_window_bounds error: %s", exc)
            return None

    def maximize_window(self, retries: int = 3) -> bool:
        """
        Maximize the Tor Browser window after it shrinks (e.g. post New Identity).

        Always re-locates the window to avoid stale handles — Tor Browser may
        change its HWND after a New Identity/Circuit reset.

        Args:
            retries: How many times to retry if the window is not yet visible.

        Returns:
            True on success.
        """
        if not PYGETWINDOW_AVAILABLE:
            return self._maximize_via_keyboard()

        for attempt in range(1, retries + 1):
            # Always force a fresh window lookup — the old handle is likely stale
            self._window = None
            if self.locate_window():
                break
            log.warning(
                "maximize_window: window not found (attempt %d/%d) — waiting...",
                attempt, retries,
            )
            time.sleep(1.0)
        else:
            log.error("maximize_window: window still not found after %d retries — trying keyboard", retries)
            return self._maximize_via_keyboard()

        try:
            if self._window.isMinimized:
                self._window.restore()
                time.sleep(0.4)
            self._window.maximize()
            time.sleep(0.4)
            log.info("Window maximized (pygetwindow)")
            return True
        except Exception as exc:
            log.error("maximize_window pygetwindow failed: %s — trying keyboard", exc)
            return self._maximize_via_keyboard()

    def _maximize_via_keyboard(self) -> bool:
        """Maximize using Alt+Space → X (Windows system menu shortcut)."""
        if not PYAUTOGUI_AVAILABLE:
            log.warning("_maximize_via_keyboard: pyautogui unavailable")
            return False
        try:
            pyautogui.hotkey("alt", "space")
            time.sleep(0.2)
            pyautogui.press("x")
            time.sleep(0.3)
            log.info("Window maximized (Alt+Space+X keyboard fallback)")
            return True
        except Exception as exc:
            log.error("_maximize_via_keyboard failed: %s", exc)
            return False

    def is_window_responsive(self) -> bool:
        """
        Lightweight liveness check — verifies the window title is still readable.

        Returns:
            True if the window appears responsive.
        """
        if not PYGETWINDOW_AVAILABLE or self._window is None:
            return True
        try:
            _ = self._window.title
            return True
        except Exception:
            return False
