"""
checkpoint_handler.py — Vercel Security Checkpoint bypass for GhostClick.

Strategy (layered, human-like):
  1. Stealth JS is injected after every navigation to hide automation signals.
  2. If a checkpoint is detected, wait up to WAIT_TIMEOUT seconds — Vercel's
     own JS challenge runs inside Tor Browser (a real Firefox) and usually
     auto-resolves by redirecting to the real page.
  3. If auto-resolve fails, rotate Tor identity (new exit IP) and retry
     navigation.  Repeat up to max_retries times.
"""

from __future__ import annotations

import logging
import time
from typing import Callable, Optional

try:
    from selenium.webdriver.common.by import By as _By
    _TAG_NAME = _By.TAG_NAME
except ImportError:
    _By = None
    _TAG_NAME = "tag name"

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Stealth JavaScript
# Injected right after every driver.get() call.  Removes or masks the signals
# that Vercel's WAF fingerprinting script looks for in Firefox/Tor Browser.
# ---------------------------------------------------------------------------
_STEALTH_JS = """
(function () {
    try {
        // 1. Hide navigator.webdriver (the most-checked flag)
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined,
            configurable: true,
        });
    } catch (e) {}

    try {
        // 2. Ensure a believable plugins list (empty in headless)
        if (navigator.plugins.length === 0) {
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3],
                configurable: true,
            });
        }
    } catch (e) {}

    try {
        // 3. Remove geckodriver / Selenium artefacts from window
        const artefacts = [
            '_Selenium_IDE_Recorder',
            '__webdriver_script_fn',
            '__driver_evaluate',
            '__webdriver_evaluate',
            '__selenium_evaluate',
            '__fxdriver_evaluate',
            '__driver_unwrapped',
            '__webdriver_unwrapped',
            '__selenium_unwrapped',
            '__fxdriver_unwrapped',
        ];
        artefacts.forEach(k => { try { delete window[k]; } catch (e) {} });
    } catch (e) {}
})();
"""

# ---------------------------------------------------------------------------
# Checkpoint page signals
# ---------------------------------------------------------------------------
_CHECKPOINT_TITLE_KEYWORDS = (
    "vercel security checkpoint",
    "just a moment",
    "security check",
    "checking your browser",
    "ddos-guard",
    "attention required",
)
_CHECKPOINT_BODY_KEYWORDS = (
    "failed to verify your browser",
    "code 21",
    "vercel security checkpoint",
    "enable javascript and cookies",
    "ray id",
)

# How long to wait for Vercel's own JS to auto-resolve the checkpoint
WAIT_TIMEOUT = 25   # seconds
WAIT_POLL    = 1.5  # seconds between checks


# ---------------------------------------------------------------------------

class VercelCheckpointHandler:
    """Detect and bypass Vercel / generic WAF security checkpoints."""

    def __init__(
        self,
        driver,                                          # selenium WebDriver
        navigator_fn: Optional[Callable[[str], bool]] = None,   # sel.navigate()
        identity_fn:  Optional[Callable[[], bool]]    = None,   # sel.new_identity()
    ):
        self.driver       = driver
        self._navigate    = navigator_fn
        self._new_identity = identity_fn

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def inject_stealth(self) -> None:
        """
        Run stealth JS in the current page context.
        Call this right after every driver.get() / navigate().
        Safe to call even if the page hasn't finished loading.
        """
        try:
            self.driver.execute_script(_STEALTH_JS)
            log.debug("Stealth JS injected")
        except Exception as exc:
            log.debug("Stealth JS injection skipped: %s", exc)

    def is_checkpoint(self) -> bool:
        """
        Return True if the current page looks like a security checkpoint.
        Checks page title, URL, and visible body text.
        """
        try:
            title = self.driver.title.lower()
            url   = self.driver.current_url.lower()
            body  = ""
            try:
                body = self.driver.find_element(_TAG_NAME, "body").text.lower()
            except Exception:
                pass

            for kw in _CHECKPOINT_TITLE_KEYWORDS:
                if kw in title:
                    log.debug("Checkpoint detected via title: '%s'", kw)
                    return True

            for kw in _CHECKPOINT_BODY_KEYWORDS:
                if kw in body:
                    log.debug("Checkpoint detected via body: '%s'", kw)
                    return True

            # Vercel's challenge page has a characteristic URL fragment
            if "/_vercel/security" in url or "/challenge" in url:
                log.debug("Checkpoint detected via URL: %s", url)
                return True

        except Exception as exc:
            log.debug("is_checkpoint error (ignored): %s", exc)

        return False

    def wait_for_resolve(
        self,
        status_callback: Optional[Callable[[str], None]] = None,
        running_check:   Optional[Callable[[], bool]]    = None,
        timeout: float = WAIT_TIMEOUT,
        poll:    float = WAIT_POLL,
    ) -> bool:
        """
        Wait for Vercel's JS challenge to auto-resolve.

        Vercel's checkpoint page runs JavaScript that sends a proof token back
        to their servers.  Since Tor Browser is a real Firefox, the script runs
        correctly and the browser is redirected to the real page automatically —
        we just need to wait.

        Returns True if the checkpoint disappeared before timeout.
        """
        _cb = status_callback or (lambda m: None)
        deadline = time.monotonic() + timeout

        _cb(f"[Checkpoint] Waiting for Vercel challenge to auto-resolve (up to {int(timeout)}s)…")
        log.info("Waiting for checkpoint auto-resolve (timeout=%ds)", timeout)

        while time.monotonic() < deadline:
            if running_check and not running_check():
                return False

            time.sleep(poll)

            if not self.is_checkpoint():
                elapsed = int(timeout - (deadline - time.monotonic()))
                log.info("Checkpoint resolved after ~%ds", elapsed)
                _cb("[Checkpoint] Resolved ✓ — continuing automation")
                return True

            remaining = int(deadline - time.monotonic())
            _cb(f"[Checkpoint] Vercel challenge running… ({remaining}s left)")

        log.warning("Checkpoint did NOT auto-resolve within %ds", timeout)
        return False

    def handle(
        self,
        url: str,
        max_retries: int = 3,
        status_callback: Optional[Callable[[str], None]] = None,
        running_check:   Optional[Callable[[], bool]]    = None,
    ) -> bool:
        """
        Full bypass sequence.

        Round 1: Wait for auto-resolve (Vercel's own JS does the work).
        Round 2+: Rotate Tor identity (fresh exit IP) → re-navigate → wait.

        Returns True if the checkpoint was cleared; False if all retries failed.
        """
        _cb = status_callback or (lambda m: None)

        for attempt in range(1, max_retries + 1):
            if running_check and not running_check():
                return False

            if attempt == 1:
                _cb("[Checkpoint] Vercel checkpoint detected — waiting for auto-resolve…")
            else:
                # Rotate identity for a new exit node
                _cb(f"[Checkpoint] Retry {attempt}/{max_retries} — rotating Tor identity…")
                if self._new_identity:
                    self._new_identity()
                time.sleep(4)  # give Tor circuit time to build

                if self._navigate:
                    _cb(f"[Checkpoint] Re-navigating to URL (attempt {attempt})…")
                    self._navigate(url)
                    self.inject_stealth()
                    time.sleep(2)

            if self.wait_for_resolve(
                status_callback=status_callback,
                running_check=running_check,
            ):
                return True

        _cb("[Checkpoint] Could not bypass checkpoint — counting as failure")
        log.warning("Vercel checkpoint bypass exhausted %d retries", max_retries)
        return False
