"""
Test suite for the Tor Browser URL Automation System.

Tests cover:
  1. Config loading with defaults and env overrides
  2. Exception hierarchy and messages
  3. URLBarDetector — missing templates, validation, exponential backoff
  4. SafeAutomation — safety gate (no paste without URL bar coords)
  5. TorBrowserController — state transitions
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config import Config, load_config
from exceptions import (
    URLBarNotFoundError,
    WindowLostError,
    PasteVerificationError,
    MaxRetriesExceededError,
)
from logger import setup_logging


class TestConfig(unittest.TestCase):
    """Test configuration loading."""

    def test_defaults(self):
        """Default Config has expected attribute types."""
        cfg = Config()
        self.assertIsInstance(cfg.tor_window_title, str)
        self.assertIsInstance(cfg.detection_confidence, float)
        self.assertGreater(cfg.detection_confidence, 0)
        self.assertLessEqual(cfg.detection_confidence, 1)
        self.assertIsInstance(cfg.max_retries, int)
        self.assertGreater(cfg.max_retries, 0)

    def test_env_override(self):
        """Environment variables override defaults."""
        with patch.dict(os.environ, {
            "DETECTION_CONFIDENCE": "0.72",
            "MAX_RETRIES": "5",
            "LOG_LEVEL": "DEBUG",
            "TARGET_URL": "https://example.com",
        }):
            cfg = load_config()
        self.assertAlmostEqual(cfg.detection_confidence, 0.72)
        self.assertEqual(cfg.max_retries, 5)
        self.assertEqual(cfg.log_level, "DEBUG")
        self.assertEqual(cfg.target_url, "https://example.com")

    def test_bool_env_variations(self):
        """SCREENSHOT_ON_FAIL parses multiple truthy/falsy strings."""
        for truthy in ("1", "true", "True", "TRUE", "yes", "YES", "on"):
            with patch.dict(os.environ, {"SCREENSHOT_ON_FAIL": truthy}):
                cfg = load_config()
            self.assertTrue(cfg.screenshot_on_fail, f"Expected True for '{truthy}'")

        for falsy in ("0", "false", "False", "no", "off"):
            with patch.dict(os.environ, {"SCREENSHOT_ON_FAIL": falsy}):
                cfg = load_config()
            self.assertFalse(cfg.screenshot_on_fail, f"Expected False for '{falsy}'")


class TestExceptions(unittest.TestCase):
    """Test custom exception messages and attributes."""

    def test_url_bar_not_found(self):
        exc = URLBarNotFoundError(attempts=7, debug_screenshot="/debug/foo.png")
        self.assertEqual(exc.attempts, 7)
        self.assertIn("7", str(exc))
        self.assertIn("/debug/foo.png", str(exc))

    def test_window_lost(self):
        exc = WindowLostError(window_title="Tor Browser")
        self.assertIn("Tor Browser", str(exc))
        self.assertEqual(exc.window_title, "Tor Browser")

    def test_paste_verification(self):
        exc = PasteVerificationError(expected_url="https://example.com")
        self.assertIn("https://example.com", str(exc))

    def test_max_retries(self):
        exc = MaxRetriesExceededError(max_retries=10)
        self.assertIn("10", str(exc))
        self.assertEqual(exc.max_retries, 10)

    def test_hierarchy(self):
        """All custom exceptions inherit from AutomationError."""
        from exceptions import AutomationError
        for cls in (URLBarNotFoundError, WindowLostError,
                    PasteVerificationError, MaxRetriesExceededError):
            self.assertTrue(issubclass(cls, AutomationError))


class TestURLBarDetector(unittest.TestCase):
    """Test URLBarDetector without a real screen or templates."""

    def setUp(self):
        from config import Config
        self.cfg = Config()
        self.cfg.debug_dir = "/tmp/test_debug"
        self.cfg.timeout_seconds = 2
        self.cfg.retry_delay = 0.5
        Path(self.cfg.debug_dir).mkdir(parents=True, exist_ok=True)

    def test_no_templates_returns_none(self):
        """When no templates are loaded, multi_template_search returns None."""
        from url_detector import URLBarDetector
        det = URLBarDetector(
            template_paths=[],
            confidence=0.85,
            debug_dir=self.cfg.debug_dir,
            config=self.cfg,
        )
        self.assertIsNone(det.multi_template_search())

    def test_missing_template_files_skipped(self):
        """Non-existent template paths are silently skipped."""
        from url_detector import URLBarDetector
        det = URLBarDetector(
            template_paths=["/nonexistent/path.png", "/another/missing.png"],
            confidence=0.85,
            debug_dir=self.cfg.debug_dir,
        )
        self.assertEqual(len(det._templates), 0)

    def test_validate_detection_no_bounds(self):
        """validate_detection returns True when no bounds are given."""
        from url_detector import URLBarDetector, Point
        det = URLBarDetector([], debug_dir=self.cfg.debug_dir)
        point = Point(100, 200)
        self.assertTrue(det.validate_detection(point, window_bounds=None))

    def test_validate_detection_in_bounds(self):
        """validate_detection returns True for coords inside the window."""
        from url_detector import URLBarDetector, Point
        det = URLBarDetector([], debug_dir=self.cfg.debug_dir)
        bounds = {"left": 0, "top": 0, "width": 1920, "height": 1080}
        self.assertTrue(det.validate_detection(Point(500, 64), bounds))

    def test_validate_detection_out_of_bounds(self):
        """validate_detection returns False for coords outside the window."""
        from url_detector import URLBarDetector, Point
        det = URLBarDetector([], debug_dir=self.cfg.debug_dir)
        bounds = {"left": 0, "top": 0, "width": 800, "height": 600}
        self.assertFalse(det.validate_detection(Point(900, 400), bounds))

    def test_wait_for_url_bar_raises_after_timeout(self):
        """wait_for_url_bar raises URLBarNotFoundError when templates missing."""
        from url_detector import URLBarDetector
        det = URLBarDetector(
            template_paths=[],
            confidence=0.85,
            debug_dir=self.cfg.debug_dir,
            config=self.cfg,
        )
        with self.assertRaises(URLBarNotFoundError):
            det.wait_for_url_bar(timeout=1, retry_interval=0.5)


class TestSafeAutomation(unittest.TestCase):
    """Test SafeAutomation safety gates and wrappers."""

    def setUp(self):
        from config import Config
        self.cfg = Config()
        self.cfg.paste_delay = 0.0
        self.cfg.addr_x = 319
        self.cfg.addr_y = 64

    def test_no_paste_without_coords_raises(self):
        """safe_paste_url raises URLBarNotFoundError when coords=None and no fallback."""
        from safe_automation import SafeAutomation
        self.cfg.addr_x = 0
        self.cfg.addr_y = 0
        sa = SafeAutomation(self.cfg)
        with self.assertRaises(URLBarNotFoundError):
            sa.safe_paste_url("https://example.com", url_bar_coords=None)

    def test_paste_uses_fallback_when_no_image_detection(self):
        """safe_paste_url uses coordinate fallback when coords=None but config has values."""
        from safe_automation import SafeAutomation
        sa = SafeAutomation(self.cfg)

        with patch("safe_automation.pyautogui") as mock_pag, \
             patch("safe_automation.PYAUTOGUI_AVAILABLE", True):
            mock_pag.click = MagicMock()
            mock_pag.hotkey = MagicMock()
            mock_pag.typewrite = MagicMock()
            mock_pag.press = MagicMock()
            result = sa.safe_paste_url("https://example.com", url_bar_coords=None)

        self.assertTrue(result)

    def test_safe_click_returns_false_without_pyautogui(self):
        """safe_click returns False when pyautogui is unavailable."""
        from safe_automation import SafeAutomation
        sa = SafeAutomation(self.cfg)
        with patch("safe_automation.PYAUTOGUI_AVAILABLE", False):
            result = sa.safe_click(100, 200)
        self.assertFalse(result)

    def test_verify_paste_success_always_true(self):
        """verify_paste_success returns True (timing guard implementation)."""
        from safe_automation import SafeAutomation
        sa = SafeAutomation(self.cfg)
        self.assertTrue(sa.verify_paste_success())


class TestTorController(unittest.TestCase):
    """Test TorBrowserController state machine and fallbacks."""

    def setUp(self):
        from config import Config
        self.cfg = Config()

    def test_initial_state_is_idle(self):
        from tor_controller import TorBrowserController, BrowserState
        ctrl = TorBrowserController(self.cfg)
        self.assertEqual(ctrl.state, BrowserState.IDLE)

    def test_locate_window_without_pygetwindow(self):
        """locate_window returns True (assumed) when pygetwindow is unavailable."""
        from tor_controller import TorBrowserController
        ctrl = TorBrowserController(self.cfg)
        with patch("tor_controller.PYGETWINDOW_AVAILABLE", False):
            result = ctrl.locate_window()
        self.assertTrue(result)

    def test_activate_window_raises_without_window(self):
        """activate_window raises WindowLostError when no window is found."""
        from tor_controller import TorBrowserController
        ctrl = TorBrowserController(self.cfg)
        with patch("tor_controller.PYGETWINDOW_AVAILABLE", True), \
             patch("tor_controller.gw") as mock_gw:
            mock_gw.getWindowsWithTitle.return_value = []
            with self.assertRaises(WindowLostError):
                ctrl.activate_window()

    def test_is_process_running_without_psutil(self):
        """is_process_running returns True (skip) when psutil is unavailable."""
        from tor_controller import TorBrowserController
        ctrl = TorBrowserController(self.cfg)
        with patch("tor_controller.PSUTIL_AVAILABLE", False):
            self.assertTrue(ctrl.is_process_running())


if __name__ == "__main__":
    setup_logging("DEBUG")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(unittest.TestLoader().loadTestsFromModule(
        sys.modules[__name__]
    ))
    sys.exit(0 if result.wasSuccessful() else 1)
