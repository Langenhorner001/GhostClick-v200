"""
Configuration loader — reads from environment variables / .env file.
Falls back to sane defaults when values are absent.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@dataclass
class Config:
    automation_mode: str = "pyautogui"
    tor_binary_path: str = r"C:\Users\Administrator\Desktop\Tor Browser\Browser\firefox.exe"
    geckodriver_path: str = r"C:\Users\Administrator\Desktop\GhostClick\GhostClick\geckodriver-v0.36.0-win32\geckodriver.exe"
    tor_control_port: int = 9151
    tor_control_password: str = ""

    tor_window_title: str = "Tor Browser"
    url_bar_template_paths: List[str] = field(default_factory=lambda: [
        "./templates/url_bar_dark.png",
        "./templates/url_bar_light.png",
    ])
    detection_confidence: float = 0.85
    max_retries: int = 10
    retry_delay: float = 1.0
    timeout_seconds: int = 30
    screenshot_on_fail: bool = True
    log_level: str = "INFO"
    log_dir: str = "logs"
    debug_dir: str = "debug"

    target_url: str = "https://poly.market/nd"
    addr_x: int = 319
    addr_y: int = 64
    click2_x: int = 428
    click2_y: int = 525
    icon_x: int = 960
    icon_y: int = 70
    paste_delay: float = 0.3
    page_load_wait: float = 12.0
    stay_after_load: float = 4.0
    after_click2_wait: float = 0.0
    after_icon_wait: float = 2.5
    loop_delay: float = 3.0


def load_config() -> Config:
    """
    Build a Config instance from environment variables.
    All keys map to their uppercase env-var equivalents.
    Invalid values fall back to their defaults instead of crashing.

    Returns:
        Populated Config dataclass.
    """
    def _bool(val: str) -> bool:
        return val.strip().lower() in ("1", "true", "yes", "on")

    def _int(val: str, default: int) -> int:
        try:
            return int(val)
        except (ValueError, TypeError):
            return default

    def _float(val: str, default: float) -> float:
        try:
            return float(val)
        except (ValueError, TypeError):
            return default

    template_env = os.getenv("URL_BAR_TEMPLATE_PATHS", "")
    template_paths = (
        [p.strip() for p in template_env.split(",") if p.strip()]
        if template_env
        else [
            "./templates/url_bar_dark.png",
            "./templates/url_bar_light.png",
        ]
    )

    cfg = Config(
        automation_mode=os.getenv("AUTOMATION_MODE", "pyautogui"),
        tor_binary_path=os.getenv("TOR_BINARY_PATH", r"C:\Users\Administrator\Desktop\Tor Browser\Browser\firefox.exe"),
        geckodriver_path=os.getenv("GECKODRIVER_PATH", r"C:\Users\Administrator\Desktop\GhostClick\GhostClick\geckodriver-v0.36.0-win32\geckodriver.exe"),
        tor_control_port=_int(os.getenv("TOR_CONTROL_PORT", "9151"), 9151),
        tor_control_password=os.getenv("TOR_CONTROL_PASSWORD", ""),
        tor_window_title=os.getenv("TOR_WINDOW_TITLE", "Tor Browser"),
        url_bar_template_paths=template_paths,
        detection_confidence=_float(os.getenv("DETECTION_CONFIDENCE", "0.85"), 0.85),
        max_retries=_int(os.getenv("MAX_RETRIES", "10"), 10),
        retry_delay=_float(os.getenv("RETRY_DELAY", "1.0"), 1.0),
        timeout_seconds=_int(os.getenv("TIMEOUT_SECONDS", "30"), 30),
        screenshot_on_fail=_bool(os.getenv("SCREENSHOT_ON_FAIL", "true")),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        log_dir=os.getenv("LOG_DIR", "logs"),
        debug_dir=os.getenv("DEBUG_DIR", "debug"),
        target_url=os.getenv("TARGET_URL", "https://poly.market/nd"),
        addr_x=_int(os.getenv("ADDR_X", "319"), 319),
        addr_y=_int(os.getenv("ADDR_Y", "64"), 64),
        click2_x=_int(os.getenv("CLICK2_X", "428"), 428),
        click2_y=_int(os.getenv("CLICK2_Y", "525"), 525),
        icon_x=_int(os.getenv("ICON_X", "960"), 960),
        icon_y=_int(os.getenv("ICON_Y", "70"), 70),
        paste_delay=_float(os.getenv("PASTE_DELAY", "0.3"), 0.3),
        page_load_wait=_float(os.getenv("PAGE_LOAD_WAIT", "12.0"), 12.0),
        stay_after_load=_float(os.getenv("STAY_AFTER_LOAD", "4.0"), 4.0),
        after_click2_wait=_float(os.getenv("AFTER_CLICK2_WAIT", "0.0"), 0.0),
        after_icon_wait=_float(os.getenv("AFTER_ICON_WAIT", "2.5"), 2.5),
        loop_delay=_float(os.getenv("LOOP_DELAY", "3.0"), 3.0),
    )

    for d in (cfg.log_dir, cfg.debug_dir):
        Path(d).mkdir(parents=True, exist_ok=True)

    return cfg
