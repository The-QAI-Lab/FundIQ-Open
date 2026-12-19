@echo off
REM One-command launcher for Windows. Creates a private virtual environment on first run, then starts FundIQ.
REM   run.bat          start and open your browser
REM   run.bat --demo   load fictional demo data first (empty installs only)
cd /d "%~dp0"
where py >nul 2>nul && (set PYCMD=py -3) || (set PYCMD=python)
if not exist .venv\Scripts\fundiq.exe (
  echo First run: setting up FundIQ, about a minute...
  %PYCMD% -m venv .venv || (echo FundIQ needs Python 3.10 or newer: https://www.python.org/downloads/ & exit /b 1)
  .venv\Scripts\pip install --quiet --upgrade pip
  .venv\Scripts\pip install --quiet .
)
if "%1"=="--demo" (.venv\Scripts\fundiq demo >nul)
if "%PORT%"=="" set PORT=8787
.venv\Scripts\fundiq serve --port %PORT% --open
