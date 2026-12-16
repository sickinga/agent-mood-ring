@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 install.py %*
) else (
  python install.py %*
)
if errorlevel 1 echo If Python is missing, install Python 3 from https://www.python.org/downloads/windows/
pause
