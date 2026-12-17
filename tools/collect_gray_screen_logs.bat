@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0collect_gray_screen_logs.ps1"
if errorlevel 1 (
  echo.
  echo Log collection did not complete.
  pause
)
