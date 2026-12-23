@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Rode o instalar.bat primeiro.
  pause
  exit /b 1
)
chcp 65001 >nul
".venv\Scripts\python.exe" cli.py %*
if errorlevel 1 pause
