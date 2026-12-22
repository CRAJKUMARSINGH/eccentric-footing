@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "RUN_ID=%~1"
set "GROUP=%~2"
if not defined GROUP set "GROUP=1-3"
if not "%GROUP%"=="1-3" if not "%GROUP%"=="4" if not "%GROUP%"=="4-6" exit /b 2
python -c "import os,re; from tools.run_state import require_open; r=os.environ['RUN_ID']; require_open(r) if re.fullmatch('[0-9]{8}T[0-9]{6}Z',r) else exit(2)" || (echo Usage: %~nx0 RUN_ID [1-3 or 4 or 4-6] & exit /b 2)
set "LAUNCHER=%~f0"
powershell -NoProfile -Command "if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {exit 1}"
if errorlevel 1 (
    if "%~3"=="elevated" exit /b 1
    powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $p=Start-Process -FilePath $env:LAUNCHER -ArgumentList @($env:RUN_ID,$env:GROUP,'elevated') -Verb RunAs -WindowStyle Hidden -PassThru; $p.WaitForExit(); exit $p.ExitCode"
    exit /b
)
set "PATH=C:\STRUDWIN;%PATH%"
set "STRUDS_PROJECT=%CD%\design-projects\rajat-villa\input"
set "LOG=output\runs\%RUN_ID%\live-%GROUP%.log"
python tools\preflight.py --json >> "%LOG%" 2>&1 || exit /b 1
python -c "from tools.preflight import require_live; require_live()" >> "%LOG%" 2>&1 || exit /b 1
python -u run_struds_pipeline.py --phase %GROUP% --execute --resume --run-id %RUN_ID% >> "%LOG%" 2>&1
exit /b %errorlevel%
