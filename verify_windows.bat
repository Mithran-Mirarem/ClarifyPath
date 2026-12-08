@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Run start_windows.bat first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python verify_installation.py
if errorlevel 1 (
  echo.
  echo Verification failed. Keep the ClarifyPath server running and check http://127.0.0.1:8765.
  pause
  exit /b 1
)
echo.
echo ClarifyPath is verified. Use http://127.0.0.1:8765
pause
