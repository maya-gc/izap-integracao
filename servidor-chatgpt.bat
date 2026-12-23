@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Rode o instalar.bat primeiro.
  pause
  exit /b 1
)
echo Servidor em http://localhost:8000/mcp  -  feche esta janela para parar.
".venv\Scripts\python.exe" servidor_mcp.py
pause
