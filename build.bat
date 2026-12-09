@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==== GlassPlayer 打包 ====
where python >nul 2>&1
if errorlevel 1 (
  echo 未找到 Python。请先到 https://www.python.org 安装 Python 3.10 或更新版本，
  echo 安装时务必勾选 "Add python.exe to PATH"，然后重新运行本文件。
  pause
  exit /b 1
)
echo [1/2] 安装依赖...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo 依赖安装失败，请检查网络后重试。
  pause
  exit /b 1
)
echo [2/2] 打包 exe（需要几分钟）...
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name GlassPlayer --icon icon.ico --add-data "icon.ico;." main.py
if errorlevel 1 (
  echo 打包失败，请把上面的报错发给我。
  pause
  exit /b 1
)
echo.
echo 完成！文件在：%~dp0dist\GlassPlayer.exe
echo 可以把它移到任意位置，第一次打开后在 右键菜单 / 设置 里勾选"开机自启"。
start "" "%~dp0dist"
pause
