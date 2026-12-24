@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.10+ is required. Install Python and run this again.
  pause
  exit /b 1
)
echo Open http://localhost:8791 after the inspector starts.
py -3 cybshield.py serve %*
