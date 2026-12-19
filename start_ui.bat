@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found on PATH. Install Python 3.10+ from python.org and tick "Add Python to PATH".
  pause
  exit /b 1
)

python -c "import openpyxl, docx, fitz, PIL" >nul 2>nul
if errorlevel 1 (
  echo Some required Python packages are missing.
  echo Run:  pip install -r requirements.txt
  echo.
  pause
  exit /b 1
)

python tools\ui.py %*
if errorlevel 1 (
  echo.
  echo Workspace UI exited with an error.
  pause
)
