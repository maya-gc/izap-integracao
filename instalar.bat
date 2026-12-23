@echo off
setlocal
cd /d "%~dp0"
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Nao encontrei o Python 3.10 ou mais novo. Instale em https://www.python.org e tente de novo.
  goto falha
)
echo Criando o ambiente em .venv ...
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv || goto falha
echo Instalando as dependencias dentro desta pasta ...
".venv\Scripts\python.exe" -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt || goto falha
echo Testando ...
".venv\Scripts\python.exe" testes.py || goto falha
echo.
echo Tudo pronto. Abra o iniciar.bat para conversar.
if not defined SEM_PAUSA pause
exit /b 0
:falha
echo.
echo A instalacao nao terminou. Veja a mensagem acima.
if not defined SEM_PAUSA pause
exit /b 1
