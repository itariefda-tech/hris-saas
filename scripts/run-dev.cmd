@echo off
setlocal
cd /d "%~dp0.."

if exist ".env" (
  for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
    if /I "%%A"=="FLASK_DEV_PORT" if not defined FLASK_DEV_PORT set "FLASK_DEV_PORT=%%B"
    if /I "%%A"=="BROWSERSYNC_DEV_PORT" if not defined BROWSERSYNC_DEV_PORT set "BROWSERSYNC_DEV_PORT=%%B"
    if /I "%%A"=="BROWSERSYNC_UI_PORT" if not defined BROWSERSYNC_UI_PORT set "BROWSERSYNC_UI_PORT=%%B"
    if /I "%%A"=="HRIS_SESSION_COOKIE_NAME" if not defined HRIS_SESSION_COOKIE_NAME set "HRIS_SESSION_COOKIE_NAME=%%B"
    if /I "%%A"=="EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED" if not defined EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED set "EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=%%B"
    if /I "%%A"=="DUTY_COVERAGE_ENABLED" if not defined DUTY_COVERAGE_ENABLED set "DUTY_COVERAGE_ENABLED=%%B"
  )
)

if not defined FLASK_DEV_PORT set "FLASK_DEV_PORT=5080"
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

set "COMSPEC_PATH=%ComSpec%"
if not defined COMSPEC_PATH set "COMSPEC_PATH=C:\Windows\System32\cmd.exe"
if not exist "%COMSPEC_PATH%" set "COMSPEC_PATH=C:\Windows\Sysnative\cmd.exe"
if not exist "%COMSPEC_PATH%" set "COMSPEC_PATH=cmd.exe"

if exist "node_modules\.bin\concurrently.cmd" if exist "node_modules\.bin\wait-on.cmd" if exist "node_modules\.bin\browser-sync.cmd" (
  call "node_modules\.bin\concurrently.cmd" --kill-others-on-fail --shell "%COMSPEC_PATH%" -n flask,sync -c blue,green "%FLASK_PY% -m flask --app app:create_app --debug run --host 127.0.0.1 --port %FLASK_DEV_PORT%" "node scripts\run-dev-sync.js"
  exit /b %ERRORLEVEL%
)

echo Optional BrowserSync dependencies are not installed. Starting Flask only on http://127.0.0.1:%FLASK_DEV_PORT%
echo Waiting for Flask readiness before opening the browser.
start "" /b node scripts\open-dev-browser.js http://127.0.0.1:%FLASK_DEV_PORT%
"%FLASK_PY%" -m flask --app app:create_app --debug run --host 127.0.0.1 --port %FLASK_DEV_PORT%
