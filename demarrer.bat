@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\pret.txt" goto lancer
echo Premier lancement : installation des dependances (Internet necessaire)...
set "PY="
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY=%%D\python.exe"
for /d %%D in ("%ProgramFiles%\Python3*") do if exist "%%D\python.exe" set "PY=%%D\python.exe"
if not defined PY set "PY=python"
"%PY%" -m venv .venv || goto erreur
rem Second essai : un antivirus peut bloquer un fichier pendant l'installation.
".venv\Scripts\python.exe" -m pip install -r requirements.txt || ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto erreur
echo ok> ".venv\pret.txt"
:lancer
".venv\Scripts\python.exe" demarrer.py %*
if errorlevel 1 pause
exit /b
:erreur
echo Installation impossible. Verifiez Internet et Python 3.11 ou plus recent, puis relancez.
pause
exit /b 1
