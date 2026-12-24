@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if /I "%~1"=="demo" goto demo
where py >nul 2>nul || goto needpy
py -3.11 -I -B -S -X utf8 tools\start.py %*
set "status=%errorlevel%"
if not "%status%"=="0" pause
popd
exit /b %status%
:needpy
echo For voice generation install Python 3.11 x64 with the py launcher.
echo Pour la synthese installe Python 3.11 x64 avec le lanceur py.
:demo
start "" "%CD%\demo\index.html"
popd
exit /b 0
