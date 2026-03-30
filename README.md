<div align="center">

```
  ██████╗ ██╗  ██╗ ██████╗ ███████╗████████╗ ██████╗██╗     ██╗ ██████╗██╗  ██╗
 ██╔════╝ ██║  ██║██╔═══██╗██╔════╝╚══██╔══╝██╔════╝██║     ██║██╔════╝██║ ██╔╝
 ██║  ███╗███████║██║   ██║███████╗   ██║   ██║     ██║     ██║██║     █████╔╝
 ██║   ██║██╔══██║██║   ██║╚════██║   ██║   ██║     ██║     ██║██║     ██╔═██╗
 ╚██████╔╝██║  ██║╚██████╔╝███████║   ██║   ╚██████╗███████╗██║╚██████╗██║  ██╗
  ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚══════╝   ╚═╝    ╚═════╝╚══════╝╚═╝ ╚═════╝╚═╝  ╚═╝
```

# GhostClick v2.0.0

### Tor Browser Intelligent URL Automation — for Windows

**The only Tor automation tool built for real environments.**
PyAutoGUI *and* Selenium modes. Runs behind RDP. Never pastes without verification.

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Version](https://img.shields.io/badge/Version-2.0.0-blueviolet?style=for-the-badge&logo=github&logoColor=white)](https://github.com/hiaistudent-jpg/GhostClick/releases)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![Selenium](https://img.shields.io/badge/Selenium-4.0%2B-43B02A?style=for-the-badge&logo=selenium&logoColor=white)](https://selenium.dev)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.8%2B-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)](https://opencv.org)
[![Tests](https://img.shields.io/badge/Tests-22%20Passing-brightgreen?style=for-the-badge&logo=pytest&logoColor=white)](tests.py)
[![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

</div>

---

## 👻 What is GhostClick?

Most Tor automation scripts are fragile one-liners that break the moment your screen resolution changes, your RDP session minimizes, or Tor decides to reset your window size.

**GhostClick** is a complete desktop application engineered for real-world use — two independent automation engines, OpenCV-powered URL bar detection, a safety gate that refuses to paste without verification, smart retry logic, and a polished GUI. Set it up once and let it run.

---

## ✨ Feature Highlights

| Feature | Description |
|---------|-------------|
| 🤖 **Dual Automation Engine** | Switch between PyAutoGUI (visual) and Selenium (background) without restarting |
| 🔍 **OpenCV URL Bar Detection** | Template matching finds the URL bar — no hardcoded coordinates required |
| 📸 **Auto-Capture Template** | Click Capture, hover over URL bar — template saved automatically in 5 seconds |
| 🛡️ **Zero-Paste Safety Gate** | Refuses to paste unless the URL bar position is confirmed on screen |
| 📍 **Auto Coordinate Capture** | Click 📍, hover over any element — coordinates captured in 3 seconds |
| 🔄 **New Circuit / New Identity** | Per-loop Tor rotation via hotkeys or Tor control port (no screen needed) |
| 📐 **Window Auto-Restore** | Re-maximizes Tor Browser after identity reset — 3 retries + keyboard fallback |
| 📊 **Exponential Backoff Retry** | Doubling wait intervals — survives Tor slowdowns and network hiccups |
| 🖼️ **Debug Screenshots** | Timestamped failure screenshots auto-saved to `debug/` |
| 📝 **Comprehensive Logging** | Color-coded console + rotating file logs in `logs/` |
| 🎨 **Dark / Light Theme** | Toggle at runtime — no restart needed |
| 🔁 **Interruptible Sleep** | STOP button responds instantly, even mid-wait |
| 🖥️ **RDP Background Mode** | Selenium mode runs with the session fully minimized |
| 🔢 **Centralized Versioning** | Single `version.py` — update once, reflects everywhere |

---

## 🖼️ UI Overview

<details>
<summary><b>Click to expand UI diagram</b></summary>

```
┌─────────────────────────────────────────┐
│  GhostClick v2.0.0          [Theme]     │  ← Fixed header
│  Tor Browser Intelligent URL Automation │
├─────────────────────────────────────────┤
│  ┌─ TARGET URL ──────────────────────┐  │
│  │  https://example.com              │  │  ← Scrollable
│  └───────────────────────────────────┘  │     cards
│  ┌─ DETECTION SETTINGS ──────────────┐  │
│  │  Min Confidence:          0.85    │  │
│  │  Max Retries:             10      │  │
│  │  Image Detection:          ☑      │  │
│  │  📸 Auto-Capture Template: [Capture (5s)] │  ← NEW
│  │  Hover mouse over URL bar, then click    │
│  └───────────────────────────────────┘  │
│  ┌─ AUTOMATION MODE ─────────────────┐  │
│  │  Mode:              [selenium ▼]  │  │
│  │  Tor Binary:  C:\...\firefox.exe  │  │
│  │  Geckodriver: C:\...\gecko.exe    │  │
│  └───────────────────────────────────┘  │
│  ┌─ FALLBACK COORDINATES ────────────┐  │
│  │  Address Bar:  X[319] Y[64]  [📍] │  │  ← One-click
│  │  Click2:      X[428] Y[525]  [📍] │  │     capture
│  │  Icon:        X[960] Y[70]   [📍] │  │
│  └───────────────────────────────────┘  │
│  ┌─ TOR ACTIONS ─────────────────────┐  │
│  │  New Circuit (Ctrl+Shift+L):   ☑  │  │
│  │  New Identity (Ctrl+Shift+U):  ☐  │  │
│  └───────────────────────────────────┘  │
│  ┌─ TIMING (seconds) ────────────────┐  │
│  │  Page Load Wait:          8.0     │  │
│  │  Stay After Load:         4.0     │  │
│  └───────────────────────────────────┘  │
├─────────────────────────────────────────┤
│  Running...          Loops: 12  Fail: 0 │  ← Fixed footer
│     [START]        [STOP]    [RESTART]  │
└─────────────────────────────────────────┘
```

</details>

---

## ⚡ Automation Modes

<details>
<summary><b>🖱️ PyAutoGUI Mode (default) — click to expand</b></summary>

Traditional screen-based automation. Requires an active, visible Windows session.

```
Start → Activate Window → OpenCV Detects URL Bar → Paste URL
      → Wait → Click2 → Click Icon → New Circuit/Identity → Maximize → Repeat
```

| | |
|---|---|
| ✅ | No extra driver setup required |
| ✅ | Works with any Tor Browser version |
| ❌ | Requires a visible RDP session |
| ❌ | Breaks if screen is covered or resolution changes |

</details>

<details>
<summary><b>🌐 Selenium Mode (background-safe) — click to expand</b></summary>

WebDriver-based automation. Runs completely in the background — even with RDP minimized.

```
Start → Launch Tor Browser via geckodriver → driver.get(url)
      → Wait → New Circuit (NEWNYM via control port) → Repeat
```

| | |
|---|---|
| ✅ | **Works with RDP session fully minimized** |
| ✅ | URL navigation without any screen interaction |
| ✅ | New Circuit/Identity via Tor control port — no keyboard needed |
| ❌ | Requires geckodriver version matching Tor Browser's Firefox |

</details>

---

## 📦 Installation

<details>
<summary><b>⚡ One-Click Setup (Recommended) — click to expand</b></summary>

```bash
git clone https://github.com/hiaistudent-jpg/GhostClick.git
cd GhostClick
```

**PowerShell / CMD *(Windows — recommended)*:**
```cmd
setup.bat
```

**Git Bash / Linux / macOS:**
```bash
bash setup.sh
```

Both scripts handle everything automatically:

| Step | What it does |
|------|-------------|
| 🔍 OS Detection | Windows (Git Bash) / Linux / macOS |
| 🐍 Python Check | Downloads and installs Python 3.11 if not found |
| ⬆️ pip Upgrade | Updates pip to the latest version |
| 📦 Packages | Installs all libraries from `requirements.txt` |
| ⚙️ Config | Creates `.env` from `.env.example` |
| 📁 Folders | Creates `logs/` `debug/` `templates/` |

</details>

<details>
<summary><b>🔧 Manual Setup — click to expand</b></summary>

```bash
git clone https://github.com/hiaistudent-jpg/GhostClick.git
cd GhostClick
pip install -r requirements.txt
python main.py
```

**Dependencies:**

| Package | Purpose |
|---------|---------|
| `pyautogui` | Screen automation — PyAutoGUI mode |
| `pygetwindow` | Window detection, activation & maximize |
| `opencv-python` | Template matching for URL bar detection |
| `Pillow` | Screenshot capture and processing |
| `selenium` | WebDriver automation — Selenium mode |
| `psutil` | Tor Browser process detection |
| `python-dotenv` | `.env` config file loading |
| `colorama` | Colored console log output |

</details>

---

## 🔧 Configuration

<details>
<summary><b>View all configuration options — click to expand</b></summary>

Copy `.env.example` to `.env` and fill in your values:

```env
TARGET_URL=https://example.com

# Automation mode: pyautogui or selenium
AUTOMATION_MODE=pyautogui
TOR_BINARY_PATH=C:\Users\you\Desktop\Tor Browser\Browser\firefox.exe
GECKODRIVER_PATH=C:\tools\geckodriver.exe
TOR_CONTROL_PORT=9051
TOR_CONTROL_PASSWORD=

# Detection
DETECTION_CONFIDENCE=0.85
MAX_RETRIES=10
TIMEOUT_SECONDS=30

# Fallback coordinates (PyAutoGUI mode)
ADDR_X=319
ADDR_Y=64

# Timing (seconds)
PAGE_LOAD_WAIT=8.0
STAY_AFTER_LOAD=4.0
LOOP_DELAY=3.0
```

> All settings can also be changed **live in the GUI** — no restart required.

</details>

---

## 🔄 Tor Circuit & Identity Rotation

| Action | Hotkey | Effect | Selenium (background)? |
|--------|--------|--------|----------------------|
| New Circuit | `Ctrl+Shift+L` | New Tor path, same identity | ✅ NEWNYM via control port |
| New Identity | `Ctrl+Shift+U` | New circuit + full browser reset | ✅ NEWNYM via control port |

> **Window shrink fix:** After New Identity, Tor Browser resets to a smaller size. GhostClick detects this, forces a fresh window handle lookup, and re-maximizes — with 3 automatic retries and a keyboard fallback (`Alt+Space → X`).

---

## 📍 Auto Coordinate Capture

No more manually guessing X/Y pixel values:

1. Click the **📍** button next to any coordinate field
2. GhostClick minimizes itself and counts down `3... 2... 1...`
3. Move your mouse to the exact target position on screen
4. Coordinates are captured and filled in automatically

---

## 🔍 Image Detection Setup

<details>
<summary><b>📸 Method 1 — Auto-Capture from GUI (Recommended) — click to expand</b></summary>

No command line needed. Everything is done directly inside GhostClick:

1. Open Tor Browser and make sure the URL bar is visible
2. In GhostClick's **Detection Settings** card, click **`Capture (5s)`**
3. The app minimizes and starts counting down **5 seconds**
4. Hover your mouse over the **Tor Browser URL bar**
5. After 5 seconds, the screenshot is taken and saved automatically as `templates/url_bar_dark.png`
6. **Image Detection checkbox turns ON automatically**
7. A popup asks if you want to also capture the **light theme** template — switch Tor to light theme and click Yes

That's it — no manual file paths, no CLI commands.

</details>

<details>
<summary><b>🖥️ Method 2 — CLI Script — click to expand</b></summary>

```bash
python create_templates.py
```

This interactive CLI script walks you through:
- Entering the URL bar region coordinates (left, top, width, height)
- Counting down while you switch to Tor Browser
- Saving both dark and light theme templates

Output files:
- `templates/url_bar_dark.png`
- `templates/url_bar_light.png`

> **First time?** Leave "Image Detection" unchecked and use Fallback Coordinates instead. Enable it after capturing templates.

</details>

---

## 🌐 Selenium Mode Setup

<details>
<summary><b>Step-by-step Selenium setup — click to expand</b></summary>

**Step 1 — Check your Tor Browser's Firefox version:**
```
Tor Browser → ≡ Menu → Help → About Tor Browser
```
Note the Firefox version (e.g. `Firefox 115.x`)

**Step 2 — Download the matching geckodriver:**
```
https://github.com/mozilla/geckodriver/releases
```
Pick the version that matches your Firefox. Extract `geckodriver.exe` to e.g. `C:\tools\`

**Step 3 — Enable Tor Control Port** *(optional, for New Circuit/Identity)*

Add to your `torrc` file:
```
ControlPort 9051
CookieAuthentication 0
```

**Step 4 — Configure in GhostClick:**
- **Tor Binary** → `C:\...\Tor Browser\Browser\firefox.exe`
- **Geckodriver** → `C:\tools\geckodriver.exe`
- **Mode** → `selenium`
- Click **START**

</details>

---

## 🏗️ Architecture

<details>
<summary><b>View project structure and module flow — click to expand</b></summary>

```
GhostClick/
├── main.py                 # Tkinter GUI + automation loop dispatcher
├── version.py              # Single source of truth for version & app name
├── config.py               # Dataclass config + .env loader + validation
├── logger.py               # Color-coded console + rotating file logging
├── exceptions.py           # Custom exception hierarchy
├── tor_controller.py       # Window locate / activate / maximize (pygetwindow)
├── url_detector.py         # OpenCV template matching + exponential backoff
├── safe_automation.py      # Guarded pyautogui wrappers
├── selenium_controller.py  # WebDriver controller + TorControlPort (NEWNYM)
├── create_templates.py     # CLI tool to capture URL bar template images
├── setup.sh                # One-click setup (Python install + pip + .env)
├── tests.py                # 22 unit tests — no Windows/Tor required
├── requirements.txt        # pip dependencies
├── .env.example            # Config template
├── templates/              # OpenCV template images (user-generated)
├── logs/                   # Timestamped automation logs
└── debug/                  # Failure screenshots (auto-saved)
```

### Module Flow

```
                     ┌──────────────┐
                     │   main.py    │  Tkinter GUI
                     │  + version   │  + loop dispatcher
                     └──────┬───────┘
            ┌───────────────┼────────────────┐
            ▼               ▼                ▼
   ┌──────────────┐  ┌────────────┐  ┌──────────────────┐
   │tor_controller│  │url_detector│  │selenium_controller│
   │(Window Mgmt) │  │  (OpenCV)  │  │(WebDriver+NEWNYM) │
   └──────┬───────┘  └─────┬──────┘  └──────────────────┘
          │                │
          └────────┬───────┘
                   ▼
          ┌─────────────────┐
          │ safe_automation │
          │(pyautogui wrap) │
          └─────────────────┘
```

</details>

---

## 🧪 Tests

<details>
<summary><b>View test details — click to expand</b></summary>

```bash
python tests.py
```

```
Ran 22 tests in 2.3s — OK
```

All 22 tests run without requiring Tor Browser, a display, or any GUI dependency. Coverage includes:

| Test Group | What it covers |
|------------|---------------|
| `TestConfig` | Default values, env overrides, bool parsing |
| `TestExceptions` | Exception hierarchy and messages |
| `TestURLBarDetector` | Missing templates, validation, exponential backoff |
| `TestSafeAutomation` | Safety gate, coordinate fallback, paste guard |
| `TestTorController` | State transitions, window detection, psutil fallback |

</details>

---

## 🔢 Version Management

GhostClick uses a single file as the source of truth for all versioning:

```python
# version.py — edit this to update version everywhere
APP_NAME    = "GhostClick"
__version__ = "2.0.0"
```

This automatically updates: window title bar, GUI header, startup logs, console banner, and `setup.sh` output — all from one place.

---

## 📦 Build Standalone EXE

<details>
<summary><b>Package as .exe (no Python needed) — click to expand</b></summary>

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "GhostClick" main.py
```

Output: `dist/GhostClick.exe`

The `.exe` bundles all dependencies. Users don't need Python installed on their machine.

</details>

---

## 📋 Changelog

<details>
<summary><b>View full changelog — click to expand</b></summary>

### v2.0.0 — GhostClick *(Current)*
- ✅ Renamed to **GhostClick** — centralized versioning via `version.py`
- ✅ **Auto-Capture Template** — 📸 button in GUI captures URL bar template in 5 seconds (no CLI needed)
- ✅ Flattened project structure — all files at root, no subfolders
- ✅ One-click `setup.sh` with automatic Python installation
- ✅ Selenium mode — full background automation, RDP-safe
- ✅ OpenCV URL bar template matching with confidence threshold
- ✅ Auto coordinate capture (📍 button, 3-second countdown)
- ✅ New Circuit + New Identity per-loop toggles
- ✅ Window re-maximize after identity reset (stale-handle safe, 3 retries)
- ✅ Exponential backoff retry logic
- ✅ Zero-paste safety gate
- ✅ Dark / Light theme toggle
- ✅ 22 unit tests — no GUI or Windows required
- ✅ Cross-platform import guards (pygetwindow / pyautogui gracefully disabled on Linux)

### v1.7 *(Legacy)*
- Basic pyautogui loop with hardcoded coordinates
- `Ctrl+Shift+U` for new identity
- No error handling, no logging, no retry logic

</details>

---

## ⚠️ Legal Notice

<details>
<summary><b>Read legal notice — click to expand</b></summary>

This tool is intended for **educational and personal automation** purposes only. You are responsible for ensuring your use complies with the terms of service of any website you interact with, as well as all applicable laws in your jurisdiction.

</details>

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

## ☕ Donations

If you feel like showing your appreciation for this project, then how about buying me a coffee.

<a href="https://ko-fi.com/mrgemini" target="_blank">
  <img src="https://ko-fi.com/img/githubbutton_sm.svg" alt="Buy Me a Coffee at ko-fi.com" height="50">
</a>

---

<div align="center">

**Built with precision. Tested with care. Made for real use.**

⭐ Star this repo if it saved you time

</div>
