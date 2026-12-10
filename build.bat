@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==== GlassPlayer build ====
where python >nul 2>&1
if errorlevel 1 (
  echo Python was not found. Please install Python 3.10 or newer from https://www.python.org
  echo and make sure to tick "Add python.exe to PATH" during setup, then run this file again.
  pause
  exit /b 1
)
echo [1/2] Installing dependencies...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Failed to install dependencies. Please check your network connection and try again.
  pause
  exit /b 1
)
echo [2/2] Building exe (this takes a few minutes)...
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name GlassPlayer --icon icon.ico --add-data "icon.ico;." main.py
if errorlevel 1 (
  echo Build failed. Please check the error messages above.
  pause
  exit /b 1
)
echo.
echo Done! The file is at: %~dp0dist\GlassPlayer.exe
echo You can move it anywhere. After the first launch, right-click the player and tick "Start with Windows" (or use Settings) to launch it at startup.
start "" "%~dp0dist"
pause
