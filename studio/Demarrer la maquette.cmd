@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "outil=.analyse\jeu-vocal\atelier2\legere\demarrer.py"
if not exist "%outil%" (
  echo Extrais le kit complet dans un dossier local, puis relance cette commande.
  popd
  pause
  exit /b 1
)
if not exist ".analyse\jeu-vocal\atelier2\legere\cpu" (
  echo Cuenima Studio - Premiere installation locale de la maquette CPU.
  echo Les cinq voix Pocket et les logiciels demandent environ 540 Mo de telechargement.
)
py -3.11 -I -B -S -X utf8 "%outil%" --installer
set "etat=%errorlevel%"
popd
if not "%etat%"=="0" (
  echo Verifie la presence de Python 3.11 x64 avec le lanceur py et consulte le guide.
  pause
)
exit /b %etat%
