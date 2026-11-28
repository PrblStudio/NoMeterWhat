@echo off
chcp 65001 >nul
cd /d "%~dp0"
set LOG=%~dp0build_exe_log.txt
if exist "%~dp0dist\NMWMeter" rmdir /s /q "%~dp0dist\NMWMeter"
echo [1/2] Installing tools, please wait...
py -3.12 -m pip install pyinstaller > "%LOG%" 2>&1
if errorlevel 1 goto fail
echo [2/2] Building the app, please wait...
py -3.12 -m PyInstaller --noconfirm --clean --windowed --name NMWMeter --icon assets\nmw.ico --add-data "assets;assets" --add-data "docs;docs" --collect-all pyaudiowpatch --collect-all soundfile --exclude-module tkinter --exclude-module matplotlib --exclude-module pandas --exclude-module IPython --exclude-module pytest main.py >> "%LOG%" 2>&1
if errorlevel 1 goto fail
copy /y docs\NMW_Manual_*.html dist\NMWMeter\ >nul
copy /y README.txt dist\NMWMeter\README.txt >nul
echo Done.
ie4uinit.exe -show >nul 2>&1
start "" "%~dp0dist\NMWMeter"
exit /b 0
:fail
echo.
echo Failed. Last lines of the log:
powershell -NoProfile -Command "Get-Content -Tail 25 -LiteralPath '%LOG%'"
echo.
echo Full log: %LOG%
pause
exit /b 1
