#!/usr/bin/env bash
# =============================================================================
#  Auto Clicker v2.0 — One-Click Setup Script
#  Works on: Windows (Git Bash), Linux, macOS
# =============================================================================

set -euo pipefail

# ── Colors ────────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
BLUE='\033[0;34m'; CYAN='\033[0;36m'; BOLD='\033[1m'; NC='\033[0m'

ok()   { echo -e "${GREEN}${BOLD}  [✓]${NC} $*"; }
warn() { echo -e "${YELLOW}${BOLD}  [!]${NC} $*"; }
err()  { echo -e "${RED}${BOLD}  [✗]${NC} $*"; }
step() { echo -e "\n${CYAN}${BOLD}━━━  $*  ━━━${NC}"; }

banner() {
echo -e "${CYAN}${BOLD}"
cat << 'EOF'
   ██████╗ ██╗  ██╗ ██████╗ ███████╗████████╗ ██████╗██╗     ██╗ ██████╗██╗  ██╗
  ██╔════╝ ██║  ██║██╔═══██╗██╔════╝╚══██╔══╝██╔════╝██║     ██║██╔════╝██║ ██╔╝
  ██║  ███╗███████║██║   ██║███████╗   ██║   ██║     ██║     ██║██║     █████╔╝
  ██║   ██║██╔══██║██║   ██║╚════██║   ██║   ██║     ██║     ██║██║     ██╔═██╗
  ╚██████╔╝██║  ██║╚██████╔╝███████║   ██║   ╚██████╗███████╗██║╚██████╗██║  ██╗
   ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚══════╝   ╚═╝    ╚═════╝╚══════╝╚═╝ ╚═════╝╚═╝  ╚═╝
EOF
# Pull version from version.py if Python is already available
_VER=$(python3 -c "from version import FULL_TITLE; print(FULL_TITLE)" 2>/dev/null \
    || python  -c "from version import FULL_TITLE; print(FULL_TITLE)" 2>/dev/null \
    || echo "GhostClick v2.0.0")
echo -e "${NC}${BOLD}                   $_VER — Setup Script${NC}"
echo -e "       ${BLUE}github.com/hiaistudent-jpg/T0R-AUT0MATION${NC}\n"
}

# ── OS Detection ──────────────────────────────────────────────────────────────
detect_os() {
    case "$OSTYPE" in
        msys*|cygwin*|mingw*) echo "windows" ;;
        linux*)               echo "linux"   ;;
        darwin*)              echo "macos"   ;;
        *)
            # Last-resort: check /proc or uname
            if [[ -f /proc/version ]] && grep -qi microsoft /proc/version 2>/dev/null; then
                echo "linux"   # WSL
            else
                echo "unknown"
            fi
            ;;
    esac
}

# ── Python Version Check ──────────────────────────────────────────────────────
# Returns 0 if the given command is Python 3.10+
python_version_ok() {
    local cmd="$1"
    command -v "$cmd" &>/dev/null || return 1
    "$cmd" - <<'PY' 2>/dev/null
import sys
ok = (sys.version_info.major, sys.version_info.minor) >= (3, 10)
sys.exit(0 if ok else 1)
PY
}

# Find the first usable Python 3.10+ — checks PATH then common Windows locations
find_python() {
    # Standard PATH search first
    for cmd in python3.13 python3.12 python3.11 python3.10 python3 python; do
        python_version_ok "$cmd" && echo "$cmd" && return 0
    done

    # Windows fallback — common install dirs not always on PATH in Git Bash
    if [[ "$OSTYPE" == msys* || "$OSTYPE" == cygwin* || "$OSTYPE" == mingw* ]]; then
        local localappdata
        localappdata=$(cmd.exe /c "echo %LOCALAPPDATA%" 2>/dev/null | tr -d '\r\n')
        local localappdata_unix
        localappdata_unix=$(cygpath "$localappdata" 2>/dev/null || echo "")
        for ver_dir in Python313 Python312 Python311 Python310; do
            for base in \
                "$localappdata_unix/Programs/Python/$ver_dir" \
                "/c/Users/$USERNAME/AppData/Local/Programs/Python/$ver_dir" \
                "/c/Program Files/Python${ver_dir//Python/}" \
                "/c/Python${ver_dir//Python/}"; do
                if [[ -f "$base/python.exe" ]]; then
                    export PATH="$base:$base/Scripts:$PATH"
                    python_version_ok "python" && echo "python" && return 0
                fi
            done
        done
    fi

    return 1
}

# ── Install Python ─────────────────────────────────────────────────────────────

PYTHON_VER="3.11.9"

install_python_windows() {
    step "Downloading Python ${PYTHON_VER} for Windows"
    local url="https://www.python.org/ftp/python/${PYTHON_VER}/python-${PYTHON_VER}-amd64.exe"
    local installer="/tmp/python-setup.exe"

    if command -v curl &>/dev/null; then
        curl -L --progress-bar -o "$installer" "$url"
    elif command -v wget &>/dev/null; then
        wget -q --show-progress -O "$installer" "$url"
    else
        err "curl/wget not found — cannot auto-download Python."
        echo -e "\n  Please download manually: ${BLUE}https://www.python.org/downloads/${NC}"
        exit 1
    fi

    ok "Installer downloaded. Running silent install…"

    # Use start /wait so CMD doesn't hijack the Git Bash terminal
    local win_installer
    win_installer=$(cygpath -w "$installer")
    cmd.exe /c "start /wait \"\" \"${win_installer}\" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0 SimpleInstall=1" 2>/dev/null || true

    ok "Python install command sent. Searching for Python…"

    # After silent install, Python lands in AppData\Local\Programs\Python\
    # Git Bash sees this as /c/Users/<name>/AppData/Local/Programs/Python/
    local localappdata
    localappdata=$(cmd.exe /c "echo %LOCALAPPDATA%" 2>/dev/null | tr -d '\r\n')
    local localappdata_unix
    localappdata_unix=$(cygpath "$localappdata" 2>/dev/null || echo "")

    local found_py=""
    for ver_dir in Python313 Python312 Python311 Python310; do
        for base in "$localappdata_unix/Programs/Python/$ver_dir" \
                    "/c/Users/$USERNAME/AppData/Local/Programs/Python/$ver_dir" \
                    "/c/Python${ver_dir//Python/}" \
                    "/c/Program Files/Python${ver_dir//Python/}"; do
            if [[ -f "$base/python.exe" ]]; then
                found_py="$base"
                break 2
            fi
        done
    done

    if [[ -n "$found_py" ]]; then
        ok "Python found at: $found_py"
        export PATH="$found_py:$found_py/Scripts:$PATH"
        # Verify it works
        if python_version_ok "python"; then
            ok "Python is ready — continuing setup…"
            return 0
        fi
    fi

    # PATH refresh needed — ask user to reopen terminal
    echo ""
    warn "Python installed but PATH not updated in this session."
    warn "Please do the following:"
    echo ""
    echo -e "  ${BOLD}1.${NC} Close this Git Bash window"
    echo -e "  ${BOLD}2.${NC} Right-click project folder → ${BOLD}Git Bash Here${NC}"
    echo -e "  ${BOLD}3.${NC} Run: ${GREEN}bash setup.sh${NC}"
    echo ""
    exit 0
}

install_python_linux() {
    step "Installing Python ${PYTHON_VER} via package manager"
    if command -v apt-get &>/dev/null; then
        ok "Using apt-get"
        sudo apt-get update -qq
        sudo apt-get install -y python3 python3-pip python3-venv python3-tk
    elif command -v dnf &>/dev/null; then
        ok "Using dnf"
        sudo dnf install -y python3 python3-pip python3-tkinter
    elif command -v pacman &>/dev/null; then
        ok "Using pacman"
        sudo pacman -Sy --noconfirm python python-pip tk
    elif command -v zypper &>/dev/null; then
        ok "Using zypper"
        sudo zypper install -y python3 python3-pip python3-tk
    else
        err "No supported package manager found (apt / dnf / pacman / zypper)."
        echo -e "  Install Python 3.10+ from: ${BLUE}https://www.python.org/downloads/${NC}"
        exit 1
    fi
}

install_python_macos() {
    step "Installing Python via Homebrew"
    if command -v brew &>/dev/null; then
        brew install python@3.11
        ok "Python installed via Homebrew."
    else
        warn "Homebrew not found — downloading installer from python.org"
        local url="https://www.python.org/ftp/python/${PYTHON_VER}/python-${PYTHON_VER}-macos11.pkg"
        curl -L --progress-bar -o /tmp/python-setup.pkg "$url"
        sudo installer -pkg /tmp/python-setup.pkg -target /
        ok "Python installed."
    fi
}

# ── pip upgrade ───────────────────────────────────────────────────────────────
upgrade_pip() {
    step "Upgrading pip"
    "$PYTHON" -m pip install --upgrade pip --quiet
    ok "pip upgraded to $("$PYTHON" -m pip --version | awk '{print $2}')"
}

# ── Install requirements ──────────────────────────────────────────────────────
install_requirements() {
    step "Installing Python packages"
    if [[ ! -f requirements.txt ]]; then
        err "requirements.txt not found — make sure you are inside the project folder."
        exit 1
    fi

    echo ""
    echo -e "  ${BOLD}Packages to install:${NC}"
    grep -v '^\s*#' requirements.txt | grep -v '^\s*$' | while read -r pkg; do
        echo -e "    ${BLUE}•${NC} $pkg"
    done
    echo ""

    "$PYTHON" -m pip install -r requirements.txt
    ok "All packages installed successfully."
}

# ── .env setup ────────────────────────────────────────────────────────────────
setup_env() {
    step "Setting up config file"
    if [[ -f .env ]]; then
        ok ".env already exists — skipping."
    elif [[ -f .env.example ]]; then
        cp .env.example .env
        ok ".env created from .env.example — open it and fill in your settings."
    else
        warn ".env.example not found — skipping .env creation."
    fi
}

# ── Runtime folders ───────────────────────────────────────────────────────────
setup_dirs() {
    mkdir -p logs debug templates
    ok "Runtime folders ready  (logs/ debug/ templates/)"
}

# ── Summary ───────────────────────────────────────────────────────────────────
print_summary() {
    local pyver
    pyver=$("$PYTHON" --version 2>&1)
    echo ""
    echo -e "${GREEN}${BOLD}╔══════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}${BOLD}║           Setup complete!  🎉               ║${NC}"
    echo -e "${GREEN}${BOLD}╚══════════════════════════════════════════════╝${NC}"
    echo ""
    echo -e "  ${BOLD}Python :${NC}  $pyver"
    echo -e "  ${BOLD}Run    :${NC}  python main.py"
    echo -e "  ${BOLD}Tests  :${NC}  python tests.py"
    echo -e "  ${BOLD}Config :${NC}  edit  .env  before first run"
    echo ""
    echo -e "  ${YELLOW}Note:${NC} This tool requires ${BOLD}Tor Browser${NC} to be installed on Windows."
    echo -e "       Download: ${BLUE}https://www.torproject.org/download/${NC}"
    echo ""
}

# ═════════════════════════════════════════════════════════════════════════════
#  MAIN
# ═════════════════════════════════════════════════════════════════════════════
banner

OS=$(detect_os)
step "Detected OS: ${BOLD}$OS"

# ── Step 1: Ensure Python 3.10+ is available ──────────────────────────────────
if PYTHON=$(find_python); then
    ok "Python found: $("$PYTHON" --version 2>&1)  →  $PYTHON"
else
    warn "Python 3.10+ not found — installing now…"
    case "$OS" in
        windows) install_python_windows ;;
        linux)   install_python_linux   ;;
        macos)   install_python_macos   ;;
        *)
            err "Unsupported OS: $OSTYPE"
            echo -e "  Install Python 3.10+ from: ${BLUE}https://www.python.org/downloads/${NC}"
            exit 1
            ;;
    esac
    # Re-check after install
    PYTHON=$(find_python) || {
        err "Python still not found after install."
        warn "Please restart your terminal and run ./setup.sh again."
        exit 1
    }
fi

# ── Step 2: pip, packages, .env, folders ─────────────────────────────────────
upgrade_pip
install_requirements
setup_env
setup_dirs
print_summary
