@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3.12 -c "import PySide6, numpy, scipy, pyaudiowpatch, soundfile" >nul 2>nul
if errorlevel 1 py -3.12 -m pip install -r requirements.txt -q
py -3.12 main.py
if errorlevel 1 pause
