# Tor Auto Clicker v2.0

## Overview

Python desktop automation tool for Tor Browser on Windows. Features a Tkinter GUI, two automation engines (PyAutoGUI and Selenium), OpenCV URL bar detection, Tor circuit/identity rotation, and auto coordinate capture.

Run with: `python main.py`

## Stack

- **Language**: Python 3.10+
- **GUI**: Tkinter (dark/light theme)
- **Automation**: PyAutoGUI + pygetwindow (visual mode), Selenium + geckodriver (background mode)
- **Image detection**: OpenCV template matching
- **Tor control**: Control port (NEWNYM signal)
- **Logging**: colorama + rotating file logs

## Project Structure

```
/
├── main.py                   # Tkinter GUI + automation loop dispatcher
├── config.py                 # Dataclass config + .env loader + validation
├── logger.py                 # Color-coded console + rotating file logging
├── exceptions.py             # Custom exception hierarchy
├── tor_controller.py         # Window locate / activate / maximize (pygetwindow)
├── url_detector.py           # OpenCV template matching + retry/backoff logic
├── safe_automation.py        # Guarded pyautogui wrappers
├── selenium_controller.py    # WebDriver controller + TorControlPort (NEWNYM)
├── create_templates.py       # CLI tool to capture URL bar template images
├── tests.py                  # 22 unit tests (run without Windows/Tor)
├── requirements.txt          # pip dependencies
├── .env.example              # Config template
├── README.md                 # Full documentation
├── templates/                # OpenCV template images (user-generated)
├── logs/                     # Timestamped automation log files
└── debug/                    # Failure screenshots (auto-saved)
```

## Key Modules

### `main.py`
- `AutoClickerApp` — Tkinter root window, all UI cards
- `_pyautogui_loop()` — visual automation thread (PyAutoGUI mode)
- `_selenium_loop()` — background automation thread (Selenium mode)
- Auto coordinate capture with 3-second countdown
- Dark/Light theme toggle
- Exponential backoff retry integration

### `tor_controller.py`
- `TorBrowserController` — finds Tor Browser window by title, activates, restores, maximizes
- `maximize_window()` — always forces fresh window handle lookup (stale handle safe), 3-retry logic, keyboard fallback (`Alt+Space+X`)

### `selenium_controller.py`
- `TorSeleniumController` — launches Tor Browser via geckodriver, `driver.get()` navigation
- `TorControlPort` — raw socket connection to Tor control port, sends `SIGNAL NEWNYM`

### `url_detector.py`
- `URLBarDetector` — OpenCV `matchTemplate` with configurable confidence threshold
- Returns center coordinates for URL bar on screen

### `config.py`
- `AppConfig` dataclass — all settings with defaults
- `.env` loading via `python-dotenv`
- URL and confidence value validation

## Automation Modes

| Mode | How it works | RDP safe? |
|------|-------------|-----------|
| PyAutoGUI | Screen-based: activate window → paste URL → click | No |
| Selenium | WebDriver: `driver.get(url)` + Tor control port NEWNYM | Yes |

## Configuration

Copy `.env.example` to `.env`:
```
TARGET_URL=https://example.com
AUTOMATION_MODE=pyautogui
TOR_BINARY_PATH=C:\...\firefox.exe
GECKODRIVER_PATH=C:\tools\geckodriver.exe
TOR_CONTROL_PORT=9051
DETECTION_CONFIDENCE=0.85
MAX_RETRIES=10
```

All settings are also editable live in the GUI.

## Testing

```bash
python tests.py
# Ran 22 tests — OK
```

Tests run without Tor Browser, pyautogui, or OpenCV installed.

## User Preferences

- User communicates in Roman Urdu / English mix
- Prefers concise technical explanations
- Project is for Windows desktop use only
