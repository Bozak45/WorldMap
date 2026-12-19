@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
py -3.12 -m venv .venv || python -m venv .venv || goto fail
:deps
if exist ".venv\installed" goto run
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
echo ok > .venv\installed
:run
".venv\Scripts\python.exe" generator.py || goto fail
exit /b
:fail
echo Verifier Python 3.12 64 bits, tkinter et Internet pour la premiere installation.
pause
