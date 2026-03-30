@echo off
setlocal EnableDelayedExpansion
title GhostClick v2.0.0 — Setup

echo.
echo  =========================================================
echo   GHOSTCLICK v2.0.0 -- Setup Script
echo   github.com/hiaistudent-jpg/T0R-AUT0MATION
echo  =========================================================
echo.

:: ── Check Python ─────────────────────────────────────────────
echo [*] Checking Python installation...

python --version >nul 2>&1
if %errorlevel% == 0 (
    for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
    echo [OK] Python !PYVER! found.
    goto :install_packages
)

python3 --version >nul 2>&1
if %errorlevel% == 0 (
    for /f "tokens=2" %%v in ('python3 --version 2^>^&1') do set PYVER=%%v
    echo [OK] Python !PYVER! found.
    set PYTHON=python3
    goto :install_packages
)

:: ── Python not found — download it ───────────────────────────
echo [!] Python not found. Downloading Python 3.11.9...
echo.

set PYTHON_URL=https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe
set INSTALLER=%TEMP%\python-setup.exe

:: Try PowerShell download
powershell -Command "& {[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%PYTHON_URL%' -OutFile '%INSTALLER%' -UseBasicParsing}" 2>nul
if %errorlevel% == 0 goto :run_installer

:: Try curl (Windows 10+)
curl -L -o "%INSTALLER%" "%PYTHON_URL%" 2>nul
if %errorlevel% == 0 goto :run_installer

echo [ERR] Could not download Python automatically.
echo       Please download from: https://www.python.org/downloads/
echo       Then run this script again.
pause
exit /b 1

:run_installer
echo [*] Installing Python silently (this may take a minute)...
"%INSTALLER%" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0 SimpleInstall=1
if %errorlevel% == 0 (
    echo [OK] Python installed successfully.
) else (
    echo [!] Silent install failed. Opening installer manually...
    echo     Make sure to check "Add python.exe to PATH" before clicking Install.
    start /wait "" "%INSTALLER%"
)

:: Refresh PATH from registry
for /f "tokens=2*" %%a in ('reg query "HKCU\Environment" /v PATH 2^>nul') do set "USER_PATH=%%b"
set "PATH=%PATH%;%USER_PATH%"

:: Also check common install location directly
for %%d in (Python313 Python312 Python311 Python310) do (
    if exist "%LOCALAPPDATA%\Programs\Python\%%d\python.exe" (
        set "PATH=%LOCALAPPDATA%\Programs\Python\%%d;%LOCALAPPDATA%\Programs\Python\%%d\Scripts;%PATH%"
    )
)

python --version >nul 2>&1
if not %errorlevel% == 0 (
    echo.
    echo [!] Please CLOSE this window, reopen PowerShell/CMD, and run setup.bat again.
    pause
    exit /b 1
)

:: ── Install packages ─────────────────────────────────────────
:install_packages
echo.
echo [*] Upgrading pip...
python -m pip install --upgrade pip --quiet

echo.
echo [*] Installing required packages...
echo.
python -m pip install -r requirements.txt
if %errorlevel% == 0 (
    echo.
    echo [OK] All packages installed.
) else (
    echo.
    echo [ERR] Some packages failed to install.
    echo       Try running: python -m pip install -r requirements.txt
    pause
    exit /b 1
)

:: ── Create .env ───────────────────────────────────────────────
if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo [OK] .env created — open it and fill in your settings.
    )
)

:: ── Create runtime folders ────────────────────────────────────
if not exist "logs"      mkdir logs
if not exist "debug"     mkdir debug
if not exist "templates" mkdir templates
echo [OK] Folders ready  (logs\ debug\ templates\)

:: ── Done ─────────────────────────────────────────────────────
echo.
echo  =========================================================
echo   Setup complete!
echo.
echo   Run the app:   python main.py
echo   Run tests:     python tests.py
echo   Edit config:   .env
echo  =========================================================
echo.
pause
