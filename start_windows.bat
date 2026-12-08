@echo off
setlocal
cd /d "%~dp0"
set "CLARIFYPATH_PORT=8765"

echo.
echo ================================================
echo           CLARIFYPATH ROUND 2 - v1.3.5
echo ================================================
echo.

if not exist frontend\index.html (
  echo ERROR: frontend\index.html is missing. Extract the complete ClarifyPath ZIP.
  pause
  exit /b 1
)
findstr /I /C:"ClarifyPath" frontend\index.html >nul
if errorlevel 1 (
  echo ERROR: This folder does not contain the expected ClarifyPath frontend.
  echo Extract ClarifyPath_Round2_v1.3.5_Launch_Fixed.zip into a new folder.
  pause
  exit /b 1
)
findstr /I /C:"BriefMind" frontend\index.html >nul
if not errorlevel 1 (
  echo ERROR: This folder contains BriefMind frontend files, not ClarifyPath.
  echo Extract the correct ClarifyPath ZIP into a new folder.
  pause
  exit /b 1
)

if not exist .venv\Scripts\python.exe (
  echo Creating ClarifyPath virtual environment...
  where py >nul 2>nul
  if not errorlevel 1 (
    py -3 -m venv .venv
  ) else (
    where python >nul 2>nul
    if errorlevel 1 (
      echo Python 3.11 or newer was not found. Install Python and enable the launcher.
      pause
      exit /b 1
    )
    python -m venv .venv
  )
  if errorlevel 1 goto setup_failed
)

call .venv\Scripts\activate.bat
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)"
if errorlevel 1 (
  echo ClarifyPath requires Python 3.11 or newer. Recreate .venv with a supported Python version.
  pause
  exit /b 1
)

python check_port.py
if errorlevel 1 (
  echo Close the process using port %CLARIFYPATH_PORT%, then run this launcher again.
  pause
  exit /b 1
)

echo Installing runtime dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 goto setup_failed

echo.
echo ClarifyPath v1.3.5 is starting at:
echo http://127.0.0.1:%CLARIFYPATH_PORT%
echo.
echo Keep this window open while using the application.
echo Press Ctrl+C to stop the server.
python -m uvicorn backend.main:app --host 127.0.0.1 --port %CLARIFYPATH_PORT%
exit /b %errorlevel%

:setup_failed
echo.
echo Setup failed. Check your Python installation and internet connection, then run this file again.
pause
exit /b 1
