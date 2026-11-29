@echo off
:: One-time setup (needs internet once, asks for administrator rights).
:: Optional: Setup.bat -ResetDatabase   wipes all accounts/progress and reseeds.
net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '%*' -Verb RunAs"
  exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup.ps1" %*
echo.
pause
