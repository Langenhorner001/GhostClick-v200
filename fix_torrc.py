"""
fix_torrc.py — Emergency torrc repair utility for GhostClick users.

Run this script if Tor Browser shows "Tor exited during startup" or
"Not connected" after GhostClick previously modified your torrc file.

Usage:
    python fix_torrc.py
    (or double-click fix_torrc.py on Windows)

What it does:
    1. Finds your Tor Browser torrc file automatically.
    2. Removes any lines injected by GhostClick (ControlPort / CookieAuthentication).
    3. Saves the cleaned file.
    4. Tor Browser will connect normally on the next launch.
"""

import sys
from pathlib import Path


# Lines that GhostClick (old version) injected — these conflict with
# Tor Browser's internal torrc-defaults and must be removed.
_GHOSTCLICK_MARKER   = "# Added by GhostClick"
_LINES_TO_STRIP      = {"ControlPort 9151", "CookieAuthentication 1"}

# Standard Tor Browser torrc location relative to firefox.exe
_TORRC_REL = Path("TorBrowser") / "Data" / "Tor" / "torrc"

# Common install locations to search when no argument is given
_DEFAULT_SEARCH_ROOTS = [
    Path(r"C:\Users\Administrator\Desktop\Tor Browser\Browser"),
    Path(r"C:\Users\Administrator\Desktop\Tor Browser"),
    Path.home() / "Desktop" / "Tor Browser" / "Browser",
    Path.home() / "Desktop" / "Tor Browser",
    Path(r"C:\Program Files\Tor Browser\Browser"),
]


def find_torrc() -> Path | None:
    """Search known locations for the torrc file."""
    for root in _DEFAULT_SEARCH_ROOTS:
        candidate = root / _TORRC_REL
        if candidate.exists():
            return candidate
        # Also try without the extra 'Browser' sub-dir level
        candidate2 = root / "Browser" / _TORRC_REL
        if candidate2.exists():
            return candidate2
    return None


def clean_torrc(path: Path) -> tuple[bool, int]:
    """
    Remove GhostClick-injected lines from the torrc file.

    Returns (changed: bool, lines_removed: int).
    """
    original = path.read_text(encoding="utf-8", errors="replace")
    lines     = original.splitlines()

    cleaned       = []
    skip_next     = False
    removed_count = 0

    for line in lines:
        stripped = line.strip()

        # Our marker comment
        if _GHOSTCLICK_MARKER in line:
            skip_next = True
            removed_count += 1
            continue

        # Lines injected right after the marker
        if skip_next and stripped in _LINES_TO_STRIP:
            removed_count += 1
            continue
        else:
            skip_next = False

        # Also remove any standalone injected lines (without marker)
        if stripped in _LINES_TO_STRIP:
            removed_count += 1
            continue

        cleaned.append(line)

    if removed_count == 0:
        return False, 0

    new_content = "\n".join(cleaned).rstrip() + "\n"
    path.write_text(new_content, encoding="utf-8")
    return True, removed_count


def main() -> None:
    print("=" * 60)
    print("  GhostClick — Tor Browser torrc Repair Utility")
    print("=" * 60)
    print()

    # Allow explicit path as first argument
    if len(sys.argv) > 1:
        torrc = Path(sys.argv[1])
        if not torrc.exists():
            print(f"ERROR: File not found: {torrc}")
            sys.exit(1)
    else:
        torrc = find_torrc()

    if torrc is None:
        print("Could not find torrc automatically.")
        print()
        print("Please provide the path manually:")
        print("  python fix_torrc.py \"C:\\path\\to\\Tor Browser\\Browser\\TorBrowser\\Data\\Tor\\torrc\"")
        sys.exit(1)

    print(f"Found torrc: {torrc}")
    print()

    changed, count = clean_torrc(torrc)

    if changed:
        print(f"Removed {count} GhostClick-injected line(s).")
        print()
        print("torrc has been repaired successfully.")
        print("You can now open Tor Browser normally — it will connect to Tor.")
    else:
        print("No GhostClick lines found in torrc.")
        print()
        print("If Tor Browser still cannot connect:")
        print("  1. Close Tor Browser completely.")
        print("  2. Delete the torrc file (Tor Browser will recreate it).")
        print(f"     File: {torrc}")
        print("  3. Restart Tor Browser.")

    print()
    input("Press Enter to exit...")


if __name__ == "__main__":
    main()
