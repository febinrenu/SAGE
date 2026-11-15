@echo off
rem ===========================================================================
rem  Sage: start the API and the web app on Windows, recovering from the usual
rem  problems on the way (missing or broken setup, an empty or damaged
rem  database, busy ports, a failed install or build).
rem
rem    start.bat           start everything and open the browser
rem    start.bat stop      stop what an earlier start.bat started
rem    start.bat reset     rebuild the database from the committed snapshot, then start
rem    start.bat docker    run the whole stack with Docker Compose instead
rem    start.bat check     start, ask one real question end to end, stop (exit code 0 = works)
rem    start.bat reset check   both: rebuild the database, then verify
rem
rem  Needs Python 3.12. The web app also needs Node.js 22.12 or later; without
rem  it the API still runs. Without Python, Docker Desktop is used if present.
rem  No API key is needed: the default model profile quotes the evidence.
rem  Logs go to .run\ (git-ignored).
rem ===========================================================================
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
set "ROOT=%CD%"
set "RUN=%ROOT%\.run"
set "VENV_PY=%ROOT%\.venv\Scripts\python.exe"
set "MODE=%~1"
set "COREPACK_ENABLE_DOWNLOAD_PROMPT=0"
set "NEXT_TELEMETRY_DISABLED=1"
set "PYTHONUTF8=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "DJANGO_SETTINGS_MODULE=config.settings.dev"
set "API_PORT="
set "WEB_PORT="
set "DO_CHECK="
set "DO_RESET="
for %%a in (%*) do (
  if /i "%%~a"=="check" set "DO_CHECK=1"
  if /i "%%~a"=="reset" set "DO_RESET=1"
)

if not exist "%RUN%" mkdir "%RUN%"

if /i "%MODE%"=="stop" goto :stop_and_exit
if /i "%MODE%"=="docker" goto :docker
if /i "%MODE%"=="help" goto :usage
if /i "%MODE%"=="/?" goto :usage

echo.
echo   Sage
echo   ----
echo.

rem Anything an earlier run of this script left running is stopped first.
call :stop_services quiet

rem ================================================================ Python ===
call :step "Looking for Python 3.12"
set "PY="
py -3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 set "PY=py -3.12"
if defined PY goto :python_found
python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)" >nul 2>&1
if not errorlevel 1 set "PY=python"
if defined PY goto :python_found
python3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 set "PY=python3.12"
if not defined PY goto :no_python
:python_found
call :ok "%PY%"

call :step "Checking the Python environment (.venv)"
if not exist "%VENV_PY%" goto :venv_create
"%VENV_PY%" -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)" >nul 2>&1
if not errorlevel 1 goto :venv_ok
echo         The existing .venv is broken or uses another Python; recreating it.
rmdir /s /q "%ROOT%\.venv"
:venv_create
%PY% -m venv "%ROOT%\.venv" >"%RUN%\venv.log" 2>&1
if not exist "%VENV_PY%" goto :fail_venv
:venv_ok
call :ok ".venv"

call :step "Checking Python packages"
set "NEED_PIP="
fc /b "%ROOT%\requirements.txt" "%ROOT%\.venv\requirements.installed" >nul 2>&1
if errorlevel 1 set "NEED_PIP=1"
"%VENV_PY%" -c "import django, rest_framework, drf_spectacular, dj_database_url, dotenv, yaml, numpy, fastembed, bs4, lxml, pypdf, markdown_it, httpx, pydantic" >nul 2>&1
if errorlevel 1 set "NEED_PIP=1"
if not defined NEED_PIP goto :pip_done
echo         Installing the API's dependencies (the first run takes a few minutes)...
"%VENV_PY%" -m pip install --upgrade pip >"%RUN%\pip.log" 2>&1
"%VENV_PY%" -m pip install -r "%ROOT%\requirements.txt" >>"%RUN%\pip.log" 2>&1
if not errorlevel 1 goto :pip_record
echo         Retrying the install once...
"%VENV_PY%" -m pip install --no-cache-dir -r "%ROOT%\requirements.txt" >>"%RUN%\pip.log" 2>&1
if errorlevel 1 goto :fail_pip
:pip_record
copy /y "%ROOT%\requirements.txt" "%ROOT%\.venv\requirements.installed" >nul
:pip_done
call :ok "packages installed"

rem ============================================================== settings ===
call :step "Checking settings (.env)"
if exist "%ROOT%\.env" goto :env_ok
copy /y "%ROOT%\.env.example" "%ROOT%\.env" >nul
echo         Created .env from .env.example: no key needed, answers quote the evidence.
:env_ok
rem If the API requires bearer keys, the web server sends the first one.
set "API_KEYS="
set "WEB_KEY="
for /f "usebackq eol=# tokens=1,* delims==" %%a in ("%ROOT%\.env") do if /i "%%a"=="SAGE_API_KEYS" set "API_KEYS=%%b"
if defined API_KEYS for /f "tokens=1 delims=, " %%k in ("%API_KEYS%") do set "WEB_KEY=%%k"
call :ok ".env"

rem ============================================================== database ===
if defined DO_RESET call :backup_database "a reset was requested"

call :step "Preparing the database"
"%VENV_PY%" manage.py migrate --noinput >"%RUN%\migrate.log" 2>&1
if not errorlevel 1 goto :migrated
call :backup_database "migrations failed"
"%VENV_PY%" manage.py migrate --noinput >"%RUN%\migrate.log" 2>&1
if errorlevel 1 goto :fail_migrate
:migrated
call :ok "migrations applied"

call :step "Checking the evidence store"
"%VENV_PY%" -c "import os, sys, django; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev'); django.setup(); from sage.infrastructure.persistence.models import Claim, Document, FactState; sys.exit(0 if Document.objects.exists() and Claim.objects.exists() and FactState.objects.exists() else 3)" >nul 2>&1
if not errorlevel 1 goto :evidence_ok
echo         Building it from the committed snapshot (a few minutes the first time)...
"%VENV_PY%" manage.py load_snapshot >"%RUN%\load_snapshot.log" 2>&1
if not errorlevel 1 goto :evidence_ok
echo         That failed; starting again from an empty database.
call :backup_database "loading the snapshot failed"
"%VENV_PY%" manage.py migrate --noinput >"%RUN%\migrate.log" 2>&1
if errorlevel 1 goto :fail_migrate
"%VENV_PY%" manage.py load_snapshot >"%RUN%\load_snapshot.log" 2>&1
if errorlevel 1 goto :fail_snapshot
:evidence_ok
call :ok "documents, claims and facts are loaded"

rem =================================================================== API ===
call :step "Starting the API"
call :find_port API_PORT 8000
> "%RUN%\api.cmd" echo @echo off
>>"%RUN%\api.cmd" echo cd /d "%ROOT%"
>>"%RUN%\api.cmd" echo set DJANGO_SETTINGS_MODULE=config.settings.dev
>>"%RUN%\api.cmd" echo set PYTHONUTF8=1
>>"%RUN%\api.cmd" echo "%VENV_PY%" manage.py runserver 127.0.0.1:%API_PORT% --noreload ^> "%RUN%\api.log" 2^>^&1
call :launch "%RUN%\api.cmd" api
if not defined LAUNCHED_PID goto :fail_launch
echo         Waiting for http://127.0.0.1:%API_PORT% to be ready
echo         (the first start builds the search index and may download a small model)...
call :wait_for "http://127.0.0.1:%API_PORT%/api/v1/ready" 900 api
if errorlevel 2 goto :fail_api_died
if errorlevel 1 goto :fail_api_timeout
call :ok "API ready on port %API_PORT%"

rem ================================================================== Node ===
call :step "Looking for Node.js 22.12 or later"
node -e "const [a, b] = process.versions.node.split('.').map(Number); process.exit(a > 22 || (a === 22 && b >= 12) ? 0 : 1)" >nul 2>&1
if errorlevel 1 goto :api_only
for /f %%v in ('node --version') do call :ok "Node %%v"

call :step "Looking for pnpm"
set "PNPM="
call pnpm --version >nul 2>&1
if not errorlevel 1 set "PNPM=pnpm"
if defined PNPM goto :pnpm_found
call corepack pnpm --version >nul 2>&1
if not errorlevel 1 set "PNPM=corepack pnpm"
if defined PNPM goto :pnpm_found
call npx --yes pnpm@9.15.0 --version >nul 2>&1
if not errorlevel 1 set "PNPM=npx --yes pnpm@9.15.0"
if not defined PNPM goto :api_only_pnpm
:pnpm_found
call :ok "%PNPM%"

pushd "%ROOT%\frontend"
call :step "Checking the web app's packages"
set "NEED_INSTALL="
if not exist "node_modules\.modules.yaml" set "NEED_INSTALL=1"
fc /b "pnpm-lock.yaml" "node_modules\.lock-installed" >nul 2>&1
if errorlevel 1 set "NEED_INSTALL=1"
if not defined NEED_INSTALL goto :install_done
echo         Installing (the first run takes a minute or two)...
call %PNPM% install --frozen-lockfile >"%RUN%\pnpm-install.log" 2>&1
if not errorlevel 1 goto :install_record
echo         Retrying the install...
call %PNPM% install >>"%RUN%\pnpm-install.log" 2>&1
if errorlevel 1 goto :fail_install
:install_record
copy /y "pnpm-lock.yaml" "node_modules\.lock-installed" >nul
:install_done
call :ok "packages installed"

call :step "Checking the production build"
set "WEB_MODE=start"
node scripts\needs-build.mjs >nul 2>&1
if not errorlevel 1 goto :build_current
echo         Building the web app (about a minute)...
set "NODE_OPTIONS=--max-old-space-size=2048" & rem # pragma: allowlist secret
call %PNPM% build >"%RUN%\build.log" 2>&1
if not errorlevel 1 goto :build_current
echo         The build failed; clearing the build cache and trying again...
if exist ".next" rmdir /s /q ".next"
call %PNPM% build >"%RUN%\build.log" 2>&1
if not errorlevel 1 goto :build_current
echo         The build failed again (see .run\build.log); using development mode instead.
set "WEB_MODE=dev"
goto :build_done
:build_current
call :ok "build ready"
:build_done
set "NODE_OPTIONS="
popd

rem =================================================================== Web ===
call :step "Starting the web app"
call :find_port WEB_PORT 3000
> "%RUN%\web.cmd" echo @echo off
>>"%RUN%\web.cmd" echo cd /d "%ROOT%\frontend"
>>"%RUN%\web.cmd" echo set SAGE_API_BASE_URL=http://127.0.0.1:%API_PORT%
>>"%RUN%\web.cmd" echo set SAGE_API_KEY=%WEB_KEY%
>>"%RUN%\web.cmd" echo set NEXT_TELEMETRY_DISABLED=1
>>"%RUN%\web.cmd" echo set COREPACK_ENABLE_DOWNLOAD_PROMPT=0
>>"%RUN%\web.cmd" echo call %PNPM% %WEB_MODE% -p %WEB_PORT% ^> "%RUN%\web.log" 2^>^&1
call :launch "%RUN%\web.cmd" web
if not defined LAUNCHED_PID goto :fail_launch
call :wait_for "http://127.0.0.1:%WEB_PORT%/api/sage/health" 300 web
if errorlevel 2 goto :fail_web_died
if errorlevel 1 goto :fail_web_timeout
call :ok "web app ready on port %WEB_PORT%"

if defined DO_CHECK goto :check

echo.
echo   Sage is running.
echo     Web app     http://localhost:%WEB_PORT%
echo     Workspace   http://localhost:%WEB_PORT%/app
echo     API docs    http://127.0.0.1:%API_PORT%/api/docs
echo     Logs        .run\api.log and .run\web.log
echo.
start "" "http://localhost:%WEB_PORT%"
echo   Leave this window open. Press any key here to stop Sage.
pause >nul
call :stop_services
exit /b 0

rem ================================================================= modes ===

:check
echo.
call :step "Asking a real question through the web app"
set "CHECK_RESULT=0"
powershell -NoProfile -Command "try { $r = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:%WEB_PORT%/api/sage/ask' -ContentType 'application/json' -Body '{\"question\": \"What is the maximum file size for invoice attachments?\"}' -TimeoutSec 120; Write-Host ('        status ' + $r.status + ', ' + $r.citations.Count + ' citation(s), model ' + $r.model); if ($r.status) { exit 0 } else { exit 1 } } catch { Write-Host ('        ' + $_); exit 1 }"
if errorlevel 1 set "CHECK_RESULT=1"
call :step "Loading the landing page and the workspace"
powershell -NoProfile -Command "try { foreach ($p in '/', '/app', '/app/knowledge') { $r = Invoke-WebRequest -UseBasicParsing -Uri ('http://127.0.0.1:%WEB_PORT%' + $p) -TimeoutSec 60; Write-Host ('        ' + $p + ' ' + $r.StatusCode); if ($r.StatusCode -ne 200) { exit 1 } }; exit 0 } catch { Write-Host ('        ' + $_); exit 1 }"
if errorlevel 1 set "CHECK_RESULT=1"
call :stop_services
echo.
if "%CHECK_RESULT%"=="0" goto :check_passed
echo   Check failed. See .run\api.log and .run\web.log.
exit /b 1
:check_passed
echo   Check passed: the API and the web app work end to end.
exit /b 0

:api_only
echo         Node.js 22.12 or later was not found, so only the API is running.
echo         Install the Node.js LTS from https://nodejs.org and run start.bat again for the web app.
goto :api_only_running
:api_only_pnpm
echo         pnpm could not be found or downloaded (corepack and npx both failed).
echo         Run "npm install -g pnpm@9" and then start.bat again for the web app.
:api_only_running
echo.
echo   The API is running: http://127.0.0.1:%API_PORT%/api/docs
if defined DO_CHECK goto :api_only_check
start "" "http://127.0.0.1:%API_PORT%/api/docs"
echo   Leave this window open. Press any key here to stop it.
pause >nul
call :stop_services
exit /b 0
:api_only_check
call :stop_services
exit /b 1

:no_python
echo         Python 3.12 was not found.
docker version >nul 2>&1
if not errorlevel 1 goto :no_python_docker
echo.
echo   Install Python 3.12 from https://www.python.org/downloads/ and tick "Add python.exe to PATH",
echo   or install Docker Desktop, then run start.bat again.
exit /b 1
:no_python_docker
echo         Docker is available; running the whole stack in containers instead.
goto :docker

:docker
echo.
docker version >nul 2>&1
if not errorlevel 1 goto :docker_up
echo   Docker is not running. Start Docker Desktop and run "start.bat docker" again.
exit /b 1
:docker_up
echo   Starting the stack with Docker Compose: web app http://localhost:3000, API http://localhost:8000.
echo   The first build takes several minutes. Press Ctrl+C to stop.
echo.
docker compose up --build
exit /b %ERRORLEVEL%

:stop_and_exit
call :stop_services
exit /b 0

:usage
echo   start.bat           start the API and the web app
echo   start.bat stop      stop them
echo   start.bat reset     rebuild the database from the snapshot, then start
echo   start.bat docker    run everything with Docker Compose
echo   start.bat check     start, ask one real question end to end, stop
exit /b 0

rem ============================================================== failures ===

:fail_venv
echo.
echo   Could not create the Python environment (.venv). The last lines of .run\venv.log:
call :tail "%RUN%\venv.log"
exit /b 1
:fail_pip
echo.
echo   Installing the API's dependencies failed twice. The last lines of .run\pip.log:
call :tail "%RUN%\pip.log"
echo   Check the internet connection (or proxy settings), then run start.bat again.
exit /b 1
:fail_migrate
echo.
echo   The database could not be prepared. The last lines of .run\migrate.log:
call :tail "%RUN%\migrate.log"
exit /b 1
:fail_snapshot
echo.
echo   The evidence store could not be built. The last lines of .run\load_snapshot.log:
call :tail "%RUN%\load_snapshot.log"
echo   The first run downloads a small embedding model; check the internet connection.
exit /b 1
:fail_launch
echo.
echo   A background process could not be started (PowerShell is needed for that).
call :stop_services quiet
exit /b 1
:fail_api_died
echo.
echo   The API stopped while starting. The last lines of .run\api.log:
call :tail "%RUN%\api.log"
call :stop_services quiet
exit /b 1
:fail_api_timeout
echo.
echo   The API did not become ready in time. The last lines of .run\api.log:
call :tail "%RUN%\api.log"
echo   If it was still downloading the embedding model, run start.bat again in a minute.
call :stop_services quiet
exit /b 1
:fail_install
popd
echo.
echo   Installing the web app's packages failed. The last lines of .run\pnpm-install.log:
call :tail "%RUN%\pnpm-install.log"
goto :api_only_running
:fail_web_died
echo.
echo   The web app stopped while starting. The last lines of .run\web.log:
call :tail "%RUN%\web.log"
goto :api_only_running
:fail_web_timeout
echo.
echo   The web app did not answer in time. The last lines of .run\web.log:
call :tail "%RUN%\web.log"
goto :api_only_running

rem =============================================================== helpers ===

:step
echo   - %~1
exit /b 0

:ok
echo         ok: %~1
exit /b 0

:tail
if not exist "%~1" goto :tail_none
powershell -NoProfile -Command "Get-Content -LiteralPath '%~1' -Tail 25 | ForEach-Object { '        ' + $_ }"
exit /b 0
:tail_none
echo         ^(no log was written^)
exit /b 0

rem pause_seconds N: wait without needing a console for input (timeout.exe does).
:pause_seconds
ping -n %~1 127.0.0.1 >nul 2>&1
exit /b 0

rem find_port VAR START: the first port from START upwards that nothing listens on.
:find_port
set /a "_port=%~2"
set /a "_limit=%~2 + 50"
:find_port_next
netstat -ano | findstr /r /c:":%_port% .*LISTENING" >nul 2>&1
if errorlevel 1 goto :find_port_found
set /a "_port+=1"
if %_port% GEQ %_limit% goto :find_port_found
goto :find_port_next
:find_port_found
if not "%_port%"=="%~2" echo         Port %~2 is in use; using %_port%.
set "%~1=%_port%"
exit /b 0

rem launch SCRIPT NAME: run SCRIPT hidden in the background; its process id goes to .run\NAME.pid.
:launch
set "LAUNCHED_PID="
for /f "usebackq" %%p in (`powershell -NoProfile -Command "(Start-Process -FilePath '%~1' -WindowStyle Hidden -PassThru).Id"`) do set "LAUNCHED_PID=%%p"
if defined LAUNCHED_PID > "%RUN%\%~2.pid" echo %LAUNCHED_PID%
exit /b 0

rem alive NAME: errorlevel 0 when the process recorded in .run\NAME.pid is still running.
:alive
set "_pid="
if exist "%RUN%\%~1.pid" set /p _pid=<"%RUN%\%~1.pid"
if not defined _pid exit /b 1
tasklist /fi "PID eq %_pid%" /nh 2>nul | findstr /c:" %_pid% " >nul
exit /b %ERRORLEVEL%

rem wait_for URL SECONDS NAME: 0 when URL answers 200, 1 on timeout, 2 if the process exited.
:wait_for
set /a "_left=%~2"
:wait_for_loop
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -Uri '%~1' -TimeoutSec 5; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 exit /b 0
call :alive %~3
if errorlevel 1 exit /b 2
set /a "_left-=4"
if %_left% LEQ 0 exit /b 1
call :pause_seconds 3
goto :wait_for_loop

rem backup_database REASON: move the SQLite database aside so it is rebuilt from scratch.
:backup_database
if not exist "%ROOT%\db.sqlite3" exit /b 0
set "_stamp="
for /f %%t in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set "_stamp=%%t"
if not defined _stamp set "_stamp=old"
move /y "%ROOT%\db.sqlite3" "%ROOT%\db.sqlite3.%_stamp%.bak" >nul 2>&1
if exist "%ROOT%\db.sqlite3" goto :backup_locked
echo         Database moved aside (%~1): db.sqlite3.%_stamp%.bak
exit /b 0
:backup_locked
echo         The database is open in another program, so it was kept (%~1).
echo         Close any other running copy of the API to rebuild it.
exit /b 0

rem stop_services [quiet]: stop the API and web processes this script started.
:stop_services
call :stop_one api
call :stop_one web
if /i not "%~1"=="quiet" echo   Stopped the API and the web app.
exit /b 0

:stop_one
call :alive %~1
if errorlevel 1 goto :stop_one_done
taskkill /pid %_pid% /t /f >nul 2>&1
:stop_one_done
if exist "%RUN%\%~1.pid" del /q "%RUN%\%~1.pid" >nul 2>&1
exit /b 0
