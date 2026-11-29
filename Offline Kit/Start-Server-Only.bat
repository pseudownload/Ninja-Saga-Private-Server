@echo off
:: Starts the servers without launching the client (e.g. to use the admin panel).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -ServerOnly
pause
