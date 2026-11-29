@echo off
:: Starts the offline servers and the game. Closing the game stops everything.
title Ninja Sage (offline) - keep this window open
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" %*
if %errorlevel% neq 0 pause
