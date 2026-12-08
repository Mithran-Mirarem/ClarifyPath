@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Run start_windows.bat once to create the virtual environment first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install -r requirements-dev.txt
if errorlevel 1 goto failed
python -m pytest -q
if errorlevel 1 goto failed
echo.
echo All ClarifyPath tests passed.
pause
exit /b 0
:failed
echo.
echo Tests or test-dependency installation failed. Review the output above.
pause
exit /b 1
