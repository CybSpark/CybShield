@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.11+ is required. Install Python and run this again.
  pause
  exit /b 1
)
py -3 -c "import pypdf, pypdfium2, PIL; assert pypdf.__version__ == '7.4.2' and PIL.__version__ == '13.0.0'" >nul 2>nul
if errorlevel 1 (
  echo Install the pinned dependencies first: py -3 -m pip install -r requirements.txt
  pause
  exit /b 1
)
echo Open http://localhost:8791 after the inspector starts.
py -3 cybshield.py serve %*
