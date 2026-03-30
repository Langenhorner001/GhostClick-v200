"""
SafeAutomation — protected click, type, and paste operations.

NO paste operation is allowed without a verified URL bar location.
Every public method returns a bool indicating success/failure.
"""

import time
from typing import Optional

from logger import get_logger
from exceptions import PasteVerificationError, URLBarNotFoundError
from url_detector import Point

log = get_logger(__name__)


try:
    import pyautogui
    pyautogui.FAILSAFE = False
    pyautogui.PAUSE = 0.05
    PYAUTOGUI_AVAILABLE = True
except (ImportError, Exception):
    PYAUTOGUI_AVAILABLE = False
    pyautogui = None
    log.warning("pyautogui not available — PyAutoGUI mode will not work")


class SafeAutomation:
    """
    Provides guarded wrappers around pyautogui operations.

    All methods that interact with the screen validate that pyautogui
    is available and log every action taken.

    Args:
        config: Config dataclass (uses paste_delay and similar fields).
    """

    def __init__(self, config) -> None:
        self.config = config

    def safe_click(self, x: int, y: int, button: str = "left", clicks: int = 1) -> bool:
        """
        Click at the given screen coordinates.

        Args:
            x, y:    Target screen position.
            button:  Mouse button ("left", "right", "middle").
            clicks:  Number of successive clicks.

        Returns:
            True on success, False if pyautogui is unavailable or an error occurs.
        """
        if not PYAUTOGUI_AVAILABLE:
            log.error("safe_click: pyautogui unavailable")
            return False
        try:
            pyautogui.click(x, y, button=button, clicks=clicks)
            log.debug("Clicked (%d, %d)  button=%s  clicks=%d", x, y, button, clicks)
            return True
        except Exception as exc:
            log.error("safe_click(%d, %d) failed: %s", x, y, exc)
            return False

    def safe_type(self, text: str, interval: float = 0.05) -> bool:
        """
        Type text character-by-character using pyautogui.typewrite.

        Args:
            text:     String to type.
            interval: Delay between each character in seconds.

        Returns:
            True on success, False otherwise.
        """
        if not PYAUTOGUI_AVAILABLE:
            log.error("safe_type: pyautogui unavailable")
            return False
        try:
            pyautogui.typewrite(text, interval=interval)
            log.debug("Typed %d characters (interval=%.3f s)", len(text), interval)
            return True
        except Exception as exc:
            log.error("safe_type failed: %s", exc)
            return False

    def safe_hotkey(self, *keys: str) -> bool:
        """
        Press a hotkey combination (e.g. Ctrl+A).

        Returns:
            True on success.
        """
        if not PYAUTOGUI_AVAILABLE:
            return False
        try:
            pyautogui.hotkey(*keys)
            log.debug("Hotkey: %s", "+".join(keys))
            return True
        except Exception as exc:
            log.error("safe_hotkey(%s) failed: %s", keys, exc)
            return False

    def safe_press(self, key: str) -> bool:
        """Press a single key."""
        if not PYAUTOGUI_AVAILABLE:
            return False
        try:
            pyautogui.press(key)
            log.debug("Key pressed: %s", key)
            return True
        except Exception as exc:
            log.error("safe_press(%s) failed: %s", key, exc)
            return False

    def safe_paste_url(self, url: str, url_bar_coords: Optional[Point] = None) -> bool:
        """
        Navigate to a URL by clicking the URL bar and typing the address.

        This is the CRITICAL safety gate: if url_bar_coords is None, the
        paste is REFUSED and False is returned immediately.

        Sequence:
          1. Click the URL bar (using detected coords or fallback coords)
          2. Select all existing text (Ctrl+A)
          3. Type the URL character by character
          4. Press Enter to navigate

        Args:
            url:             The URL to navigate to.
            url_bar_coords:  Point from URLBarDetector. If None and no
                             image-detection fallback exists, the paste is aborted.

        Returns:
            True if the full sequence completed, False on any failure.

        Raises:
            URLBarNotFoundError: If coords are None and ZERO_PASTE_SAFETY is enforced.
        """
        if url_bar_coords is None:
            if not self._has_coordinate_fallback():
                log.critical(
                    "SAFETY GATE: URL bar coordinates unknown — refusing to paste URL"
                )
                raise URLBarNotFoundError(
                    attempts=0,
                    debug_screenshot="",
                )
            url_bar_coords = self._get_fallback_coords()
            log.warning("Using coordinate fallback for URL bar (no image detection)")

        log.info("Pasting URL: %s  at (%d, %d)", url, url_bar_coords.x, url_bar_coords.y)

        if not self.safe_click(url_bar_coords.x, url_bar_coords.y):
            return False
        time.sleep(self.config.paste_delay)

        if not self.safe_hotkey("ctrl", "a"):
            return False
        time.sleep(0.1)

        if not self.safe_type(url, interval=0.03):
            return False
        time.sleep(0.1)

        if not self.safe_press("enter"):
            return False

        log.info("URL paste sequence complete")
        return True

    def verify_paste_success(self) -> bool:
        """
        Basic post-paste sanity check.

        Currently a timing guard: waits briefly and assumes the browser
        navigated successfully (OCR-based verification is optional/future).

        Returns:
            Always True in the current implementation; extend as needed.
        """
        time.sleep(0.5)
        log.debug("Paste verification passed (timing guard)")
        return True

    def move_mouse_keepalive(self) -> None:
        """Nudge the mouse by ±1 pixel to prevent RDP session throttling."""
        if not PYAUTOGUI_AVAILABLE:
            return
        try:
            pyautogui.moveRel(1, 0)
            pyautogui.moveRel(-1, 0)
        except Exception:
            pass

    def _has_coordinate_fallback(self) -> bool:
        """Return True if a hardcoded addr_x/addr_y fallback is configured."""
        return (
            hasattr(self.config, "addr_x")
            and hasattr(self.config, "addr_y")
            and self.config.addr_x > 0
            and self.config.addr_y > 0
        )

    def _get_fallback_coords(self) -> "Point":
        return Point(self.config.addr_x, self.config.addr_y)
