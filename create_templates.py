"""
Template Creation Helper — captures URL bar screenshots for use as detection templates.

Usage:
    python create_templates.py

Instructions:
    1. Open Tor Browser and navigate to any page
    2. Make sure the URL bar is visible and not focused/active
    3. Run this script — it will count down and then screenshot the URL bar region
    4. Inspect the saved images in ./templates/ and adjust coordinates if needed

Tips:
    • Run once with the default (dark) Tor Browser theme
    • Change to light theme in Tor settings and run again for the light template
    • Templates should be 200–400px wide and 25–40px tall for best matching
"""

import os
import sys
import time
from pathlib import Path

try:
    import pyautogui
    from PIL import Image
    AVAILABLE = True
except ImportError:
    AVAILABLE = False

TEMPLATE_DIR = "./templates"
Path(TEMPLATE_DIR).mkdir(exist_ok=True)


def countdown(seconds: int = 5) -> None:
    for i in range(seconds, 0, -1):
        print(f"  Taking screenshot in {i}...", end="\r", flush=True)
        time.sleep(1)
    print()


def capture_region(output_path: str, left: int, top: int, width: int, height: int) -> None:
    """Capture a specific screen region and save it as a PNG."""
    screen = pyautogui.screenshot(region=(left, top, width, height))
    screen.save(output_path)
    print(f"  Saved: {output_path}  ({width}x{height} px)")


def main() -> None:
    if not AVAILABLE:
        print("Error: pyautogui and Pillow must be installed.")
        print("       pip install pyautogui Pillow")
        sys.exit(1)

    print("=" * 55)
    print("  Tor Browser URL Bar Template Creator")
    print("=" * 55)
    print()
    print("Position 1: Dark theme URL bar")
    print()
    print("Please ensure:")
    print("  • Tor Browser is open and maximized")
    print("  • URL bar is visible (not focused/typing mode)")
    print("  • Dark theme is active in Tor Browser")
    print()

    try:
        left = int(input("Enter URL bar LEFT pixel (default 0):   ") or 0)
        top = int(input("Enter URL bar TOP pixel (default 40):   ") or 40)
        width = int(input("Enter URL bar WIDTH pixels (default 400): ") or 400)
        height = int(input("Enter URL bar HEIGHT pixels (default 30):  ") or 30)
    except ValueError:
        print("Invalid input — using defaults")
        left, top, width, height = 0, 40, 400, 30

    print()
    print("Switch to Tor Browser now (do not click anything)...")
    countdown(5)

    capture_region(os.path.join(TEMPLATE_DIR, "url_bar_dark.png"), left, top, width, height)

    print()
    print("Position 2: Light theme URL bar")
    print()
    print("Please now:")
    print("  • Switch Tor Browser to Light theme (Settings > General)")
    print("  • Keep the URL bar visible and unfocused")
    print()
    input("Press Enter when ready...")

    countdown(5)
    capture_region(os.path.join(TEMPLATE_DIR, "url_bar_light.png"), left, top, width, height)

    print()
    print("Template creation complete!")
    print(f"Templates saved in: {os.path.abspath(TEMPLATE_DIR)}")
    print()
    print("Next: Run  python main.py  and enable Image Detection in the GUI.")


if __name__ == "__main__":
    main()
