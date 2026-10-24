@echo off
setlocal
cd /d "%~dp0.."
if not defined HRIS_SESSION_COOKIE_NAME set "HRIS_SESSION_COOKIE_NAME=session"

set "FLASK_PY="

if exist "C:\Users\Administrator\.venv-presensi\Scripts\python.exe" (
  set "FLASK_PY=C:\Users\Administrator\.venv-presensi\Scripts\python.exe"
)

if not defined FLASK_PY if exist ".\.venv\Scripts\python.exe" set "FLASK_PY=.\.venv\Scripts\python.exe"

if not defined FLASK_PY set "FLASK_PY=python"

if not defined FLASK_SECRET (
  if exist "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" (
    for /f %%S in ('%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -Command "[guid]::NewGuid()"') do set "FLASK_SECRET=%%S"
  )
  if not defined FLASK_SECRET set "FLASK_SECRET=dev-%RANDOM%-%RANDOM%-%RANDOM%-%RANDOM%-%RANDOM%-%RANDOM%-%RANDOM%-%RANDOM%"
  if defined FLASK_SECRET (
    echo Generated FLASK_SECRET for this dev session.
  ) else (
    echo Failed to generate FLASK_SECRET. Set FLASK_SECRET manually.
    exit /b 1
  )
)

if not defined FLASK_DEV_PORT set "FLASK_DEV_PORT=5080"
echo Starting Flask directly on http://127.0.0.1:%FLASK_DEV_PORT% (no BrowserSync).
"%FLASK_PY%" -m flask --app app:create_app --debug run --host 127.0.0.1 --port %FLASK_DEV_PORT%
