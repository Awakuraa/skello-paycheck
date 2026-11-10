@echo off
cd /d "%~dp0"
if exist "%~dp0dist\SkelloMoney.exe" (
  start "" "%~dp0dist\SkelloMoney.exe"
) else (
  start "" "%LOCALAPPDATA%\SkelloMoney-Dev\.venv\Scripts\pythonw.exe" "%~dp0interface.py"
)
