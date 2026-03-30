"""
URLBarDetector — image-based URL bar detection using OpenCV template matching.

Detection pipeline:
  1. Take a screenshot of the full screen
  2. Run multi-template matching in grayscale
  3. Return center coordinates of the best match above confidence threshold
  4. On failure: save a debug screenshot, apply exponential backoff, retry
"""

import os
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from logger import get_logger
from exceptions import URLBarNotFoundError

log = get_logger(__name__)


try:
    import cv2
    import numpy as np
    OPENCV_AVAILABLE = True
except ImportError:
    OPENCV_AVAILABLE = False
    log.warning("opencv-python not installed — image detection disabled")

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except (ImportError, Exception):
    PYAUTOGUI_AVAILABLE = False
    pyautogui = None

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


class Point:
    """Simple 2-D coordinate pair."""

    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y

    def __repr__(self) -> str:
        return f"Point(x={self.x}, y={self.y})"


class URLBarDetector:
    """
    Detects the Tor Browser URL bar on screen via OpenCV template matching.

    Args:
        template_paths: List of PNG template file paths (dark + light theme).
        confidence:     Minimum match confidence (0–1). Default 0.85.
        debug_dir:      Directory for debug screenshots on failures.
        config:         Full config object (used for max_retries, retry_delay, etc.)
    """

    def __init__(
        self,
        template_paths: List[str],
        confidence: float = 0.85,
        debug_dir: str = "debug",
        config=None,
    ) -> None:
        self.template_paths = template_paths
        self.confidence = confidence
        self.debug_dir = debug_dir
        self.config = config
        self._templates: List = []

        Path(debug_dir).mkdir(parents=True, exist_ok=True)
        self._load_templates()

    def _load_templates(self) -> None:
        """Pre-load and grayscale-convert all template images."""
        if not OPENCV_AVAILABLE:
            log.warning("OpenCV unavailable — template loading skipped")
            return

        for path in self.template_paths:
            if not os.path.exists(path):
                log.warning("Template not found: %s", path)
                continue
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                log.warning("Failed to load template image: %s", path)
                continue
            self._templates.append((path, img))
            log.info("Loaded template: %s  shape=%s", path, img.shape)

        if not self._templates:
            log.warning(
                "No valid templates loaded — detection will fall back to coordinate-based clicking"
            )

    def _screenshot_as_gray_array(self):
        """Capture the screen and return a grayscale numpy array."""
        if not PYAUTOGUI_AVAILABLE or not PIL_AVAILABLE or not OPENCV_AVAILABLE:
            return None
        try:
            pil_img = pyautogui.screenshot()
            arr = np.array(pil_img.convert("L"), dtype=np.uint8)
            return arr
        except Exception as exc:
            log.error("Screenshot capture failed: %s", exc)
            return None

    def multi_template_search(self) -> Optional[Point]:
        """
        Run template matching for every loaded template and return the best match.

        Returns:
            Point with screen coordinates of the URL bar centre,
            or None if no template exceeds the confidence threshold.
        """
        if not self._templates:
            return None

        screen_gray = self._screenshot_as_gray_array()
        if screen_gray is None:
            return None

        best_val = 0.0
        best_point: Optional[Point] = None

        for path, template in self._templates:
            th, tw = template.shape[:2]
            result = cv2.matchTemplate(screen_gray, template, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)

            log.debug(
                "Template '%s' — match=%.4f  threshold=%.2f",
                os.path.basename(path), max_val, self.confidence,
            )

            if max_val > best_val:
                best_val = max_val
                if max_val >= self.confidence:
                    center_x = max_loc[0] + tw // 2
                    center_y = max_loc[1] + th // 2
                    best_point = Point(center_x, center_y)

        if best_point:
            log.info(
                "URL bar detected at (%d, %d)  confidence=%.4f",
                best_point.x, best_point.y, best_val,
            )
        else:
            log.debug("Best match %.4f below threshold %.2f", best_val, self.confidence)

        return best_point

    def validate_detection(self, coords: Point, window_bounds: Optional[dict] = None) -> bool:
        """
        Verify detected coordinates are within the browser window bounds.

        Args:
            coords:        Detected point to validate.
            window_bounds: Dict with left/top/width/height from TorBrowserController.

        Returns:
            True if valid or window_bounds unavailable.
        """
        if window_bounds is None:
            return True

        left = window_bounds["left"]
        top = window_bounds["top"]
        right = left + window_bounds["width"]
        bottom = top + window_bounds["height"]

        valid = left <= coords.x <= right and top <= coords.y <= bottom
        if not valid:
            log.warning(
                "Detected coords (%d, %d) outside window bounds (%d,%d)–(%d,%d)",
                coords.x, coords.y, left, top, right, bottom,
            )
        return valid

    def save_debug_screenshot(self, tag: str = "") -> str:
        """
        Capture and save a timestamped debug screenshot.

        Args:
            tag: Optional label appended to the filename.

        Returns:
            Path to the saved screenshot.
        """
        if not PYAUTOGUI_AVAILABLE:
            return ""
        try:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            label = f"_{tag}" if tag else ""
            filename = os.path.join(self.debug_dir, f"debug{label}_{ts}.png")
            pyautogui.screenshot(filename)
            log.warning("Debug screenshot saved: %s", filename)
            return filename
        except Exception as exc:
            log.error("Could not save debug screenshot: %s", exc)
            return ""

    def wait_for_url_bar(
        self,
        timeout: int = 30,
        retry_interval: float = 1.0,
        window_bounds: Optional[dict] = None,
    ) -> Point:
        """
        Poll for the URL bar with exponential backoff until found or timeout.

        Args:
            timeout:        Maximum seconds to wait before raising.
            retry_interval: Initial wait between retries (doubles each attempt, max 10 s).
            window_bounds:  Optional bounds dict from TorBrowserController.

        Returns:
            Point at the URL bar centre.

        Raises:
            URLBarNotFoundError: After exhausting all retries.
        """
        deadline = time.monotonic() + timeout
        attempt = 0
        delay = retry_interval
        last_screenshot = ""

        while time.monotonic() < deadline:
            attempt += 1
            log.info("URL bar detection attempt %d (timeout in %.1fs)", attempt, deadline - time.monotonic())

            coords = self.multi_template_search()

            if coords is not None:
                if self.validate_detection(coords, window_bounds):
                    return coords
                log.warning("Coordinates failed validation — retrying")

            last_screenshot = self.save_debug_screenshot(f"attempt{attempt}")

            wait = min(delay, 10.0)
            log.warning("URL bar not found — waiting %.1f s before retry %d", wait, attempt + 1)
            time.sleep(wait)
            delay *= 2

        raise URLBarNotFoundError(attempts=attempt, debug_screenshot=last_screenshot)
