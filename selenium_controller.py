"""
TorSeleniumController — drives Tor Browser via Selenium WebDriver.

Key advantages over PyAutoGUI mode:
  • Works with minimized / background RDP sessions (no screen interaction)
  • Direct URL navigation — no URL bar clicking required
  • New Circuit via Tor Control Port (NEWNYM) — fully background

Setup on Windows:
  1. Get geckodriver version matching your Tor Browser Firefox version:
       Help → About Tor Browser  → note Firefox version
       https://github.com/mozilla/geckodriver/releases
  2. Put geckodriver.exe anywhere (e.g. C:\\tools\\geckodriver.exe)
  3. Tor Browser binary path:
       C:\\Users\\<you>\\Desktop\\Tor Browser\\Browser\\firefox.exe
  4. (Optional) Enable Tor control port in torrc:
       ControlPort 9151
       CookieAuthentication 1   ← Tor Browser default (cookie-based)
"""

import re
import socket
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from logger import get_logger
from exceptions import AutomationError

log = get_logger(__name__)

_SELENIUM_ERR: str = ""

try:
    from selenium import webdriver
    from selenium.webdriver.firefox.options import Options
    from selenium.webdriver.firefox.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.common.action_chains import ActionChains
    from selenium.common.exceptions import WebDriverException, UnexpectedAlertPresentException
    SELENIUM_AVAILABLE = True
except ImportError as _e:
    SELENIUM_AVAILABLE = False
    _SELENIUM_ERR = str(_e)
    log.warning("selenium not installed — run: pip install selenium")


# ──────────────────────────────────────────────────────────────────────────────
# Tor Control Port
# ──────────────────────────────────────────────────────────────────────────────

class TorControlPort:
    """
    Minimal Tor control-port client for NEWNYM (new circuit) signal.
    Works fully in background — no screen interaction needed.

    Authentication order tried automatically:
      1. Cookie file  (Tor Browser default — control_auth_cookie)
      2. Password     (if set in config)
      3. No auth      (last resort)
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 9151,
                 password: str = "", cookie_path: str = "") -> None:
        self.host = host
        self.port = port
        self.password = password
        self.cookie_path = cookie_path  # path to control_auth_cookie file

    # ── private helpers ────────────────────────────────────────────────────

    def _cookie_hex(self) -> str:
        """
        Read and hex-encode the Tor Browser control_auth_cookie file.
        Returns empty string if the file does not exist or cannot be read.
        """
        if not self.cookie_path:
            return ""
        try:
            data = Path(self.cookie_path).read_bytes()
            return data.hex()
        except Exception as exc:
            log.debug("Cookie auth file not readable (%s): %s", self.cookie_path, exc)
            return ""

    def _connect_and_auth(self, s: socket.socket) -> None:
        """
        Try authentication methods in order:
          cookie hex → password → no-auth.
        Raises AutomationError if all methods fail.
        """
        def _send_auth(payload: bytes) -> str:
            s.sendall(payload)
            return self._recv_reply(s)

        # 1. Cookie auth (Tor Browser default)
        cookie = self._cookie_hex()
        if cookie:
            reply = _send_auth(f"AUTHENTICATE {cookie}\r\n".encode())
            if reply.startswith("250"):
                log.debug("Tor control auth: cookie OK")
                return
            log.debug("Cookie auth failed (%s) — trying next method", reply.strip())

        # 2. Password auth
        if self.password:
            reply = _send_auth(f'AUTHENTICATE "{self.password}"\r\n'.encode())
            if reply.startswith("250"):
                log.debug("Tor control auth: password OK")
                return
            log.debug("Password auth failed (%s) — trying no-auth", reply.strip())

        # 3. No auth (open control port — uncommon but supported)
        reply = _send_auth(b"AUTHENTICATE\r\n")
        if reply.startswith("250"):
            log.debug("Tor control auth: no-auth OK")
            return

        raise AutomationError(f"Tor control auth failed: {reply.strip()}")

    @staticmethod
    def _recv_reply(s: socket.socket) -> str:
        """
        Read a complete Tor control-port reply (may be multi-line).
        Tor uses CRLF line endings; replies end with a line like "250 OK\r\n".
        We read until we see a line that starts with a 3-digit code followed
        by a space (final line), which signals the end of the response.
        """
        buf = b""
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            buf += chunk
            # A final reply line matches: "NNN <text>\r\n"
            for line in buf.split(b"\r\n"):
                if len(line) >= 4 and line[:3].isdigit() and line[3:4] == b" ":
                    return buf.decode(errors="replace")
            # If all lines so far are continuation lines ("NNN-..."), keep reading
            if not buf.endswith(b"\r\n"):
                continue
            break
        return buf.decode(errors="replace")

    def _talk(self, *commands: str) -> str:
        """Open a connection, authenticate, send commands, return last reply."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(5)
            s.connect((self.host, self.port))
            self._connect_and_auth(s)
            last = ""
            for cmd in commands:
                s.sendall(f"{cmd}\r\n".encode())
                last = self._recv_reply(s)
            return last.strip()

    def new_circuit(self) -> bool:
        """Send SIGNAL NEWNYM — fully background, works with RDP minimized."""
        try:
            reply = self._talk("SIGNAL NEWNYM")
            if "250" in reply:
                log.info("NEWNYM OK — new circuit granted")
                return True
            log.warning("NEWNYM unexpected reply: %s", reply)
            return False
        except OSError as exc:
            log.error(
                "Tor control port %s:%d unreachable: %s  "
                "→ Make sure Tor Browser is running & ControlPort is enabled in torrc.",
                self.host, self.port, exc,
            )
            return False
        except AutomationError as exc:
            log.error("Tor control auth error: %s", exc)
            return False

    def bootstrap_progress(self) -> int:
        """
        Return Tor bootstrap progress 0–100.
        100 means fully connected. Returns -1 if control port is unreachable.
        """
        try:
            reply = self._talk("GETINFO status/bootstrap-phase")
            match = re.search(r"PROGRESS=(\d+)", reply)
            if match:
                return int(match.group(1))
            return -1
        except Exception:
            return -1


# ──────────────────────────────────────────────────────────────────────────────
# Selenium Controller
# ──────────────────────────────────────────────────────────────────────────────

class TorSeleniumController:
    """
    Launches and controls Tor Browser via geckodriver.

    Important:
      • Do NOT set proxy options — Tor Browser routes through Tor automatically.
      • Geckodriver version must match the Firefox version bundled in Tor Browser.
    """

    # Default Tor Browser marionette port (used for --connect-existing)
    MARIONETTE_PORT = 2828

    def __init__(self, config) -> None:
        self.config = config
        self.driver: Optional["webdriver.Firefox"] = None
        # Derive the control_auth_cookie path from the Tor binary location.
        # Tor Browser stores it at: <browser dir>\TorBrowser\Data\Tor\control_auth_cookie
        _binary = getattr(config, "tor_binary_path", "").strip()
        _cookie = (
            str(Path(_binary).parent / "TorBrowser" / "Data" / "Tor" / "control_auth_cookie")
            if _binary else ""
        )
        self._control = TorControlPort(
            port=getattr(config, "tor_control_port", 9151),
            password=getattr(config, "tor_control_password", ""),
            cookie_path=_cookie,
        )
        self._last_error: str = ""
        self._attached_to_existing: bool = False  # True when we reused a running browser

    # ── public ────────────────────────────────────────────────────────────────

    def connect(self, attach_if_running: bool = True) -> bool:
        """
        Connect to Tor Browser via geckodriver.

        Strategy (when attach_if_running=True, the default):
          1. If Tor Browser is already open → attach to it with --connect-existing
             (no new window opened, no port conflict, no "Tor exited" error)
          2. If Tor Browser is NOT open    → launch a fresh instance

        Returns True on success; sets self._last_error on failure.
        """
        if not SELENIUM_AVAILABLE:
            self._last_error = (
                "selenium package not installed.\n"
                "Run:  pip install selenium"
            )
            log.error(self._last_error)
            return False

        # Drop any previous Selenium session
        self.quit()
        self._attached_to_existing = False

        binary = getattr(self.config, "tor_binary_path", "").strip()
        gecko  = getattr(self.config, "geckodriver_path", "").strip()

        if not binary:
            self._last_error = (
                "Tor binary path is empty.\n"
                "Set it to:  C:\\...\\Tor Browser\\Browser\\firefox.exe"
            )
            log.error(self._last_error)
            return False

        if not Path(binary).exists():
            self._last_error = (
                f"Tor binary not found at:\n  {binary}\n"
                "Check the path in AUTOMATION MODE settings."
            )
            log.error(self._last_error)
            return False

        if gecko and not Path(gecko).exists():
            self._last_error = (
                f"geckodriver not found at:\n  {gecko}\n"
                "Download from: https://github.com/mozilla/geckodriver/releases"
            )
            log.error(self._last_error)
            return False

        # ── decide: attach to existing or launch new ───────────────────────────
        if attach_if_running:
            if self._is_marionette_ready():
                # Marionette port 2828 open → Tor was opened with marionette support.
                # Attach directly without touching the existing window.
                log.info("Marionette port %d open — attaching to existing session", self.MARIONETTE_PORT)
                if self._attach_existing(gecko):
                    return True
                log.warning("--connect-existing failed despite port being open — fresh launch")

            elif self._is_tor_socks_available():
                # Tor Browser is running (SOCKS port 9150 up) but marionette is NOT
                # enabled — user opened it normally, not via StartTorWithMarionette.bat.
                # Do NOT kill their browser; return a clear, actionable error instead.
                self._last_error = (
                    "Tor Browser is running but cannot be controlled by GhostClick.\n\n"
                    "Fix: Open Tor Browser using  StartTorWithMarionette.bat  (in the GhostClick folder).\n"
                    "That file enables automation support. After Tor connects, click START again.\n\n"
                    "Alternatively, uncheck 'Use already-open Tor' — GhostClick will manage the browser itself."
                )
                log.error(self._last_error)
                return False

            else:
                # Tor is not running at all — safe to do a fresh launch.
                log.info("Tor Browser not detected — launching fresh instance")

        # ── fresh launch (attach=False, or attach=True but Tor not running) ──
        if binary:
            self._kill_existing_tor(binary)
        return self._launch_new(binary, gecko)

    # ── connection helpers ─────────────────────────────────────────────────────

    def _attach_existing(self, gecko: str) -> bool:
        """Attach geckodriver to a running Tor Browser's Marionette port."""
        options = Options()
        options.page_load_strategy = "eager"
        try:
            if gecko:
                service = Service(
                    executable_path=gecko,
                    service_args=[
                        "--marionette-port", str(self.MARIONETTE_PORT),
                        "--connect-existing",
                    ],
                )
                self.driver = webdriver.Firefox(service=service, options=options)
            else:
                # Try without explicit geckodriver path
                service = Service(
                    service_args=[
                        "--marionette-port", str(self.MARIONETTE_PORT),
                        "--connect-existing",
                    ],
                )
                self.driver = webdriver.Firefox(service=service, options=options)

            self.driver.implicitly_wait(15)
            self.driver.set_page_load_timeout(60)
            self._attached_to_existing = True
            log.info("Attached to existing Tor Browser (marionette port %d)", self.MARIONETTE_PORT)
            return True

        except WebDriverException as exc:
            log.warning("--connect-existing failed: %s", str(exc).split("\n")[0])
            self.driver = None
            return False
        except Exception as exc:
            log.warning("--connect-existing unexpected error: %s", exc)
            self.driver = None
            return False

    # ── torrc repair (removes any lines previously injected by GhostClick) ──────

    _TORRC_MARKER = "# Added by GhostClick"

    def _repair_torrc(self, binary_path: str) -> None:
        """
        Remove any lines that a previous GhostClick version injected into the
        user's Tor Browser torrc file.

        Background: an earlier version of GhostClick appended 'ControlPort 9151'
        and 'CookieAuthentication 1' to the torrc.  Tor Browser already sets
        these internally via torrc-defaults, so the duplicate entries cause a
        startup conflict — Tor exits with "error in your torrc file".

        This method strips our marker comment and the lines that follow it.
        It is safe to call even if no such lines exist.
        """
        try:
            torrc = Path(binary_path).parent / "TorBrowser" / "Data" / "Tor" / "torrc"
            if not torrc.exists():
                return

            original = torrc.read_text(encoding="utf-8", errors="replace")
            if self._TORRC_MARKER not in original:
                return  # nothing to clean up

            cleaned_lines = []
            skip = False
            for line in original.splitlines():
                if self._TORRC_MARKER in line:
                    skip = True          # start skipping from our marker onwards
                    continue
                if skip and line.strip() in ("ControlPort 9151", "CookieAuthentication 1"):
                    continue             # skip the lines we injected
                skip = False             # stop skipping after our block
                cleaned_lines.append(line)

            cleaned = "\n".join(cleaned_lines).rstrip() + "\n"
            torrc.write_text(cleaned, encoding="utf-8")
            log.info("torrc repaired — removed GhostClick-injected ControlPort lines: %s", torrc)

        except Exception as exc:
            log.warning("_repair_torrc failed: %s", exc)

    def _launch_new(self, binary: str, gecko: str) -> bool:
        """Kill any conflicting processes and launch a fresh Tor Browser."""
        if binary:
            # Clean up any ControlPort lines injected by a previous GhostClick
            # version — they conflict with Tor Browser's built-in torrc-defaults
            # and cause "Tor exited during startup" crashes.
            self._repair_torrc(binary)

        options = Options()
        options.binary_location = binary
        # Return as soon as HTML is parsed (DOMContentLoaded), don't wait for
        # all images / stylesheets / iframes — critical on slow Tor network.
        options.page_load_strategy = "eager"

        try:
            if gecko:
                service = Service(executable_path=gecko)
                log.info("Launching new Tor Browser via geckodriver: %s", gecko)
                self.driver = webdriver.Firefox(service=service, options=options)
            else:
                log.info("geckodriver_path not set — searching PATH for geckodriver")
                self.driver = webdriver.Firefox(options=options)

            self.driver.implicitly_wait(15)
            # Hard cap: if page still not ready after 60 s, raise TimeoutException
            # so navigate() can handle it gracefully instead of hanging forever.
            self.driver.set_page_load_timeout(60)
            log.info("New Tor Browser launched  binary=%s", binary)
            return True

        except WebDriverException as exc:
            short = str(exc).split("\n")[0]
            self._last_error = (
                f"geckodriver/Tor Browser launch failed:\n{short}\n\n"
                "Common causes:\n"
                "  1. geckodriver version does not match Tor Browser Firefox\n"
                "  2. Path contains spaces — try wrapping in quotes\n"
                "  3. Tor Binary or Geckodriver path is wrong"
            )
            log.error("Selenium launch error: %s", exc)
            return False
        except Exception as exc:
            self._last_error = f"Unexpected launch error: {exc}"
            log.exception("Selenium launch unexpected error")
            return False

    def wait_for_tor_connection(
        self,
        timeout: int = 120,
        poll: float = 2.0,
        status_callback: Optional[Callable[[str], None]] = None,
        running_check: Optional[Callable[[], bool]] = None,
    ) -> bool:
        """
        Block until Tor is fully bootstrapped (PROGRESS=100) or timeout expires.

        Strategy:
          1. Primary   — Tor control port  GETINFO status/bootstrap-phase
          2. Fallback  — browser page title / URL inspection

        Args:
            timeout:        Max seconds to wait before giving up.
            poll:           Seconds between each check.
            status_callback: Called with a status string on each tick.
            running_check:  Optional callable — if it returns False, exit early
                            (used so the STOP button cancels the wait immediately).

        Returns True when connected, False on timeout or if stopped.
        """
        def _cb(msg: str) -> None:
            log.info(msg)
            if status_callback:
                status_callback(msg)

        def _still_running() -> bool:
            return running_check() if running_check else True

        deadline = time.monotonic() + timeout
        _cb("Waiting for Tor to connect…")

        while time.monotonic() < deadline:
            if not _still_running():
                log.info("Tor wait cancelled — automation stopped by user")
                return False

            # ── Method 1: control port ─────────────────────────────────────
            progress = self._control.bootstrap_progress()
            if progress == 100:
                _cb("Tor connected! (bootstrap 100%) — starting automation")
                return True
            if progress >= 0:
                _cb(f"[Tor] Bootstrapping… {progress}%  (waiting for 100%)")
                time.sleep(poll)
                continue

            # ── Method 2: page title / URL fallback ────────────────────────
            if self.is_alive():
                try:
                    title = self.driver.title.lower()
                    url_now = self.driver.current_url.lower()
                    connecting_keywords = (
                        "connecting", "connect to tor", "tor network settings",
                        "bootstrapping",
                    )
                    if any(kw in title or kw in url_now for kw in connecting_keywords):
                        _cb(f"[Tor] Connecting… (page: '{self.driver.title}')")
                        time.sleep(poll)
                        continue
                    # No connecting keywords → assume connected
                    _cb("Tor connected! (page title clear) — starting automation")
                    return True
                except Exception:
                    pass

            _cb(f"[Tor] Waiting for connection… ({int(deadline - time.monotonic())}s left)")
            time.sleep(poll)

        _cb("WARNING: Tor connection timed out — continuing anyway")
        log.warning("Tor connection wait timed out after %ds", timeout)
        return False

    # Seconds to wait for driver.get() before force-stopping the page load.
    # Keeps automation moving on slow Tor exits or Vercel JS-challenge pages.
    NAV_TIMEOUT = 30

    def navigate(self, url: str) -> bool:
        """
        Navigate to URL with a hard 30-second wall-clock timeout.

        driver.get() runs in a daemon thread.  If the page has not fired its
        load/DOMContentLoaded event within NAV_TIMEOUT seconds (common on slow
        Tor exits or Vercel security challenge pages), we inject window.stop()
        to abort the remaining network requests and continue automation with
        whatever DOM is already available.

        This approach works regardless of page_load_strategy and works for both
        fresh-launch and attach-to-existing-browser sessions.
        """
        if not self._check_driver():
            return False

        done_evt = threading.Event()
        nav_exc: list = [None]

        def _do_get():
            try:
                self.driver.get(url)
            except Exception as exc:
                nav_exc[0] = exc
            finally:
                done_evt.set()

        t = threading.Thread(target=_do_get, daemon=True)
        t.start()
        completed = done_evt.wait(timeout=self.NAV_TIMEOUT)

        if not completed:
            # Page still loading — stop it now and carry on.
            log.warning(
                "navigate: page not loaded after %ds — injecting window.stop() for %s",
                self.NAV_TIMEOUT, url,
            )
            try:
                self.driver.execute_script("window.stop();")
            except Exception:
                pass
            done_evt.wait(timeout=5)  # give the thread a moment to exit cleanly

        exc = nav_exc[0]
        if exc is not None:
            if "Timeout" in type(exc).__name__:
                log.warning("Page load timeout (%s) — continuing with partial DOM", url)
            else:
                log.error("Navigate to '%s' failed: %s", url, exc)
                return False

        log.info("Navigated → %s", url)
        self._inject_stealth()
        return True

    # stealth JS — also injected right after driver creation
    _STEALTH_JS = (
        "(function(){"
        "try{Object.defineProperty(navigator,'webdriver',{get:()=>undefined,configurable:true});}catch(e){}"
        "try{['_Selenium_IDE_Recorder','__webdriver_script_fn','__driver_evaluate',"
        "'__webdriver_evaluate','__selenium_evaluate','__fxdriver_evaluate',"
        "'__driver_unwrapped','__webdriver_unwrapped','__selenium_unwrapped',"
        "'__fxdriver_unwrapped'].forEach(function(k){try{delete window[k];}catch(e){}});}catch(e){}"
        "})();"
    )

    def _inject_stealth(self) -> None:
        """Silently inject anti-detection JS into the current page context."""
        try:
            self.driver.execute_script(self._STEALTH_JS)
            log.debug("Stealth JS injected")
        except Exception:
            pass  # about:blank or protected page — safe to ignore

    def new_circuit(self) -> bool:
        """New circuit via Tor control port — background-safe."""
        return self._control.new_circuit()

    def new_identity(self) -> bool:
        """
        Trigger Tor Browser's real New Identity.

        Attempt order:
          1. Selenium chrome-context click — finds the actual 'New Identity'
             button in Tor Browser's browser UI (toolbar) via geckodriver's
             privileged CONTEXT_CHROME.  Background-safe, no screen needed.
          2. PyAutoGUI button click — template-matching or window-bounds fallback.
          3. Soft fallback — control-port NEWNYM + browser storage clear.
        """
        # Method 1: chrome context (most reliable, no screen interaction)
        if self._check_driver():
            if self._new_identity_chrome_context():
                return True
            log.warning("Chrome context failed — trying PyAutoGUI button click")

        # Method 2: PyAutoGUI (requires visible window)
        if self._new_identity_via_button():
            return True

        # Method 3: soft fallback
        log.warning("All UI methods failed — soft new-identity (control port + clear)")
        return self._new_identity_soft()

    # ── Method 1: Selenium chrome context ─────────────────────────────────────

    def _new_identity_chrome_context(self) -> bool:
        """
        Use geckodriver's CONTEXT_CHROME to click the New Identity button directly
        in Tor Browser's browser chrome (toolbar area).

        This is fully background-safe — works even when Tor Browser is minimised or
        running in an RDP session.  No screen coordinates required.

        The button exists in the browser chrome with one of these attributes
        (varies by Tor Browser version):
          • data-l10n-id="toolbar-new-identity"  (Tor Browser 12+)
          • id="new-identity-button"
          • tooltiptext / title / label containing "New Identity"
        """
        _SELECTORS = [
            "[data-l10n-id='toolbar-new-identity']",
            "[data-l10n-id='torbutton-new-identity']",
            "#new-identity-button",
            "#torbutton-new-identity",
            "toolbarbutton[label*='New Identity']",
            "toolbarbutton[tooltiptext*='New Identity']",
            "toolbarbutton[title*='New Identity']",
        ]
        try:
            self.driver.set_context("chrome")
            clicked = False
            for sel in _SELECTORS:
                try:
                    btn = self.driver.find_element(By.CSS_SELECTOR, sel)
                    btn.click()
                    clicked = True
                    log.info("New Identity clicked via chrome context (%s)", sel)
                    break
                except Exception:
                    continue

            if not clicked:
                log.warning("New Identity button not found in any chrome-context selector")
                return False

        except Exception as exc:
            log.warning("_new_identity_chrome_context setup failed: %s", exc)
            return False
        finally:
            try:
                self.driver.set_context("content")
            except Exception:
                pass

        # Handle confirmation dialog (JS alert — Tor Browser may show one)
        time.sleep(0.6)
        try:
            self.driver.switch_to.alert.accept()
            log.info("New Identity confirm dialog accepted")
        except Exception:
            pass  # no dialog — fine

        # Wait for window shrink + reopen (up to 20 s)
        return self._wait_for_new_identity_window()

    # ── Method 2: PyAutoGUI button click ───────────────────────────────────────

    # Path to the captured New Identity button template
    _NI_TEMPLATE = "./templates/new_identity_btn.png"

    def _find_new_identity_button(self) -> Optional[tuple]:
        """
        Locate the New Identity button on screen.

        Strategy (in order):
          1. OpenCV template matching using captured template image
             (./templates/new_identity_btn.png — captured via GUI button)
          2. Window-bounds fallback: rightmost icon in the toolbar row
             (window.right - 55px, window.top + 38px)

        Returns (x, y) centre of button, or None if all methods fail.
        """
        # ── Method 1: template matching ───────────────────────────────────
        tpl_path = Path(self._NI_TEMPLATE)
        if tpl_path.exists():
            try:
                import cv2
                import numpy as np
                import pyautogui as _pag2
                template = cv2.imread(str(tpl_path), cv2.IMREAD_COLOR)
                if template is not None:
                    screenshot = _pag2.screenshot()
                    screen_np = cv2.cvtColor(
                        np.array(screenshot), cv2.COLOR_RGB2BGR
                    )
                    result = cv2.matchTemplate(
                        screen_np, template, cv2.TM_CCOEFF_NORMED
                    )
                    _, max_val, _, max_loc = cv2.minMaxLoc(result)
                    if max_val >= 0.75:
                        th, tw = template.shape[:2]
                        cx = max_loc[0] + tw // 2
                        cy = max_loc[1] + th // 2
                        log.info(
                            "New Identity button found via template (conf=%.2f) at (%d, %d)",
                            max_val, cx, cy,
                        )
                        return (cx, cy)
                    log.debug(
                        "Template confidence %.2f < 0.75 — falling back to bounds", max_val
                    )
            except Exception as exc:
                log.debug("Template matching failed: %s", exc)

        # ── Method 2: window-bounds fallback ─────────────────────────────
        try:
            from tor_controller import TorBrowserController
            ctrl = TorBrowserController(self.config)
            if ctrl.locate_window():
                bounds = ctrl.get_window_bounds()
                if bounds:
                    bx = bounds["left"] + bounds["width"] - 55
                    by = bounds["top"] + 38
                    log.info(
                        "New Identity button estimated via bounds at (%d, %d)", bx, by
                    )
                    return (bx, by)
        except Exception as exc:
            log.debug("Bounds fallback failed: %s", exc)

        return None

    def _new_identity_via_button(self) -> bool:
        """
        Click the New Identity (broom) button in Tor Browser's toolbar.

        Detection: OpenCV template matching (preferred) → window bounds estimate.
        Confirmation: JS alert (Selenium) → Enter key (PyAutoGUI).
        Post-shrink: waits for Tor Browser to reopen and switches Selenium
                     to the new window handle so automation continues.
        """
        try:
            import pyautogui as _pag
        except (ImportError, Exception):
            log.warning("_new_identity_via_button: pyautogui unavailable")
            return False

        pos = self._find_new_identity_button()
        if pos is None:
            log.warning("_new_identity_via_button: button not found on screen")
            return False

        btn_x, btn_y = pos
        try:
            _pag.moveTo(btn_x, btn_y, duration=0.25)
            time.sleep(0.1)
            _pag.click(btn_x, btn_y)
            log.info("Clicked New Identity button at (%d, %d)", btn_x, btn_y)
        except Exception as exc:
            log.warning("_new_identity_via_button: click failed: %s", exc)
            return False

        # Wait for confirmation dialog
        time.sleep(0.8)

        # ── Accept confirmation ────────────────────────────────────────────
        confirmed = False
        if self.driver:
            try:
                alert = self.driver.switch_to.alert
                alert.accept()
                confirmed = True
                log.info("New Identity JS alert accepted")
            except Exception:
                pass

        if not confirmed:
            try:
                _pag.press("enter")
                confirmed = True
                log.info("New Identity dialog confirmed via Enter key")
            except Exception as exc:
                log.warning("Dialog confirm failed: %s", exc)

        # Shared wait logic
        self._wait_for_new_identity_window()
        return True

    # ── Shared post-shrink window recovery ─────────────────────────────────────

    def _wait_for_new_identity_window(self) -> bool:
        """
        After New Identity is triggered (via any method), Tor Browser closes all
        windows and opens a fresh one.  This method:
          1. Waits up to 20 s for a new window handle to appear.
          2. Switches the Selenium session to the new window handle.

        Returns True if a handle was recovered, False if timed out (the next
        is_alive() check will trigger a full reconnect in that case).
        """
        log.info("Waiting for Tor Browser New Identity restart (≤20 s)…")
        deadline = time.monotonic() + 20.0
        while time.monotonic() < deadline:
            time.sleep(0.8)
            if self.driver:
                try:
                    handles = self.driver.window_handles
                    if handles:
                        self.driver.switch_to.window(handles[0])
                        log.info("New Identity complete — on window %s", handles[0])
                        return True
                except Exception:
                    pass  # driver may briefly lose the handle during restart
        log.warning("Window not recovered in 20 s — is_alive() will reconnect")
        return False

    def _new_identity_soft(self) -> bool:
        """
        Soft fallback: clear browser storage + control-port NEWNYM.
        No window animation, but changes the Tor exit IP and clears state.
        """
        cleared = False
        if self._check_driver():
            try:
                self.driver.delete_all_cookies()
                self.driver.execute_script(
                    "try{localStorage.clear();}catch(e){}"
                    "try{sessionStorage.clear();}catch(e){}"
                )
                cleared = True
                log.info("Browser storage cleared (soft new-identity)")
            except Exception as exc:
                log.warning("Storage clear failed: %s", exc)

        circuit_ok = self._control.new_circuit()
        return cleared or circuit_ok

    def is_alive(self) -> bool:
        """Return True if the WebDriver session is still responsive."""
        if self.driver is None:
            return False
        try:
            _ = self.driver.current_url
            return True
        except Exception:
            return False

    def quit(self) -> None:
        """Close the browser and free the driver."""
        if self.driver is not None:
            try:
                self.driver.quit()
                log.info("Selenium driver closed")
            except Exception:
                pass
            self.driver = None

    # ── internal ──────────────────────────────────────────────────────────────

    def _is_tor_socks_available(self) -> bool:
        """
        Return True if Tor's SOCKS proxy port (9150 for Tor Browser, 9050 for system Tor)
        is listening — meaning Tor Browser is running but marionette may not be enabled.
        """
        for socks_port in (9150, 9050):
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(0.5)
                    if s.connect_ex(("127.0.0.1", socks_port)) == 0:
                        log.debug("Tor SOCKS port %d is open", socks_port)
                        return True
            except Exception:
                pass
        return False

    def _is_marionette_ready(self) -> bool:
        """
        Return True if Tor Browser's Marionette port (2828) is listening.

        This is the most reliable indicator that a geckodriver-managed Tor Browser
        is already running and can be attached to via --connect-existing.
        A manually-opened Tor Browser does NOT expose this port, so we won't
        mistakenly try to attach to it.
        """
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.5)
                result = s.connect_ex(("127.0.0.1", self.MARIONETTE_PORT))
                if result == 0:
                    log.debug("Marionette port %d is open", self.MARIONETTE_PORT)
                    return True
        except Exception:
            pass
        log.debug("Marionette port %d not available — no attachable session", self.MARIONETTE_PORT)
        return False

    def _kill_existing_tor(self, binary_path: str) -> None:
        """
        Terminate any running Tor Browser (firefox.exe) processes that share
        the same installation directory as the configured binary.

        This prevents "Tor exited during startup" conflicts caused by an
        already-open Tor Browser instance holding the control/SOCKS ports.
        """
        try:
            import psutil
        except ImportError:
            log.debug("psutil not available — skipping existing Tor Browser check")
            return

        if not binary_path:
            return

        tor_dir = Path(binary_path).parent
        killed: list[str] = []

        for proc in psutil.process_iter(["pid", "name", "exe"]):
            try:
                exe = proc.info.get("exe") or ""
                name = (proc.info.get("name") or "").lower()
                if name not in ("firefox.exe", "tor.exe"):
                    continue
                # Only kill processes that belong to the same Tor Browser install
                if exe and Path(exe).parent == tor_dir:
                    log.info("Terminating existing Tor process: %s (pid %d)", exe, proc.pid)
                    proc.terminate()
                    killed.append(f"{name}(pid={proc.pid})")
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        if killed:
            time.sleep(2)          # give OS time to release ports
            log.info("Closed existing Tor Browser processes: %s", ", ".join(killed))
        else:
            log.debug("No existing Tor Browser processes found — clean launch")

    def _check_driver(self) -> bool:
        if self.is_alive():
            return True
        log.warning("WebDriver session lost — reconnecting...")
        return self.connect()
