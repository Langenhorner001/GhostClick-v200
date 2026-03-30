@echo off
:: StartTorWithMarionette.bat
:: Opens Tor Browser with Marionette (automation) support enabled.
:: Use this INSTEAD of the normal Tor Browser shortcut when you want
:: GhostClick to attach to your existing Tor window.

set TOR_EXE=C:\Users\Administrator\Desktop\Tor Browser\Browser\firefox.exe

if not exist "%TOR_EXE%" (
    echo ERROR: Tor Browser not found at:
    echo   %TOR_EXE%
    echo.
    echo Edit this file and update the TOR_EXE path to match your install.
    pause
    exit /b 1
)

echo Starting Tor Browser with automation support...
start "" "%TOR_EXE%" -marionette
echo Done. Wait for Tor to connect, then click START in GhostClick.
timeout /t 3 >nul
