@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === NoMeterWhat: build everything ===
call build_exe.bat
if errorlevel 1 exit /b 1
call plugin\build_plugin.bat
echo.
echo All done. App: dist\NMWMeter   Plugin: installed to the VST3 folder.
pause
