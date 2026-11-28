@echo off
chcp 65001 >nul
cd /d "%~dp0"
if "%~1"=="elevated" goto start
fltmc >nul 2>&1
if errorlevel 1 (
  echo Requesting administrator permission to install into the VST3 folder...
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList 'elevated' -Verb RunAs"
  exit /b
)
:start
set LOG=%~dp0build_log.txt
set BUILD=%LOCALAPPDATA%\NMWPluginBuild
set DEST=%CommonProgramFiles%\VST3
if exist "%BUILD%" rmdir /s /q "%BUILD%"
echo [1/3] Preparing and downloading JUCE, please wait...
cmake -S . -B "%BUILD%" -A x64 > "%LOG%" 2>&1
if errorlevel 1 goto fail
echo [2/3] Building the plugin. This takes several minutes - the window is not frozen.
powershell -NoProfile -Command "cmake --build '%BUILD%' --config Release -- /nologo /v:minimal /clp:NoSummary 2>&1 | Tee-Object -FilePath '%LOG%' -Append; exit $LASTEXITCODE"
if errorlevel 1 goto fail
echo [3/3] Installing to %DEST%
if exist "%DEST%\NMWSender.vst3" rmdir /s /q "%DEST%\NMWSender.vst3"
xcopy /E /I /Y /Q "%BUILD%\NMWSender_artefacts\Release\VST3\NMWSender.vst3" "%DEST%\NMWSender.vst3" >nul
if errorlevel 1 goto fail
echo Done. Rescan plug-ins in your DAW.
timeout /t 8 >nul
exit /b 0
:fail
echo.
echo Failed. Last lines of the log:
powershell -NoProfile -Command "Get-Content -Tail 25 -LiteralPath '%LOG%'"
echo.
echo Full log: %LOG%
start "" notepad "%LOG%"
pause
exit /b 1
