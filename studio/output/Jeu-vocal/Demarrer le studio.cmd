@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0..\..\.analyse\jeu-vocal" || exit /b 1
if not exist ".\serveur.py" goto incomplet
if not exist "..\voix-locales\env\Scripts\python.exe" goto incomplet
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "TEMP=%CD%\temp"
set "TMP=%TEMP%"
if not exist ".\temp" mkdir ".\temp"
"..\voix-locales\env\Scripts\python.exe" -B -u ".\serveur.py"
if errorlevel 1 (
 echo Le studio s'est arrete. Consulter les journaux dans le dossier logs du studio.
 pause
 exit /b 1
)
exit /b 0
:incomplet
echo Pour un essai CPU, ouvre Demarrer la maquette.cmd a la racine du kit.
echo Studio incomplet. Voir README.md a la racine pour preparer les paquets et les modeles.
echo Pour ecrire sans installation, ouvrir output\Jeu-vocal\studio.html dans un navigateur.
pause
exit /b 1
