@echo off
REM run_phase.bat — single-phase STRUDS runner (one phase at a time discipline)
REM
REM Usage:
REM   scripts\run_phase.bat N              run phase N for RAJAT VILLA (dry-run)
REM   scripts\run_phase.bat N --execute    run phase N live
REM   scripts\run_phase.bat N jinly 3s     run phase N for Jinalaya jinly3s
REM
REM Phase numbers: 0=recover 1=launch 2=attach 3=analyse 4=design 5=footing 6=save
REM
REM NEVER pass a range (N-M) here. Run one phase, check the log, then run the next.
REM See design-projects/rajat-villa/jinalaya/STALL_GUIDE.md for what to send when a phase stalls.

setlocal

if "%1"=="" (
    echo ERROR: phase number required.
    echo Usage: scripts\run_phase.bat N [--execute] [building version]
    echo   N = 0..6
    exit /b 2
)

REM Reject a range argument
echo %1 | findstr /R "^[0-9]-[0-9]$" >nul 2>&1
if %errorlevel%==0 (
    echo ERROR: phase range '%1' rejected. Run one phase at a time.
    echo See design-projects/rajat-villa\jinalaya\STALL_GUIDE.md for the one-phase discipline.
    exit /b 2
)

set PHASE=%1
set EXECUTE=
set BUILDING=
set VERSION=

:parse
shift
if "%1"=="--execute" (
    set EXECUTE=--execute
    goto parse
)
if "%1"=="jinly" (
    set BUILDING=--building jinly
    if not "%2"=="" (
        set VERSION=--version %2
        shift
    )
    goto parse
)
if not "%1"=="" goto parse

cd /d "%~dp0.."
echo.
echo ============================================================
echo  STRUDS single-phase run
echo  Phase  : %PHASE%
echo  Mode   : %EXECUTE% (blank = dry-run preflight)
echo  Building: %BUILDING% %VERSION%
echo ============================================================
echo.

python run_struds_pipeline.py --phase %PHASE% %BUILDING% %VERSION% %EXECUTE%
set RC=%errorlevel%

echo.
echo ============================================================
echo  Phase %PHASE% exit code: %RC%
if %RC%==0  echo  Result : PASS
if %RC%==1  echo  Result : FAIL — check struds_pipeline_log.txt
if %RC%==10 echo  Result : Preflight passed. Re-run with --execute to go live.
if %RC%==11 echo  Result : Preflight FAIL — fix the listed problems first.
echo ============================================================
echo.
echo Next step: review the last 50 lines of struds_pipeline_log.txt
echo   Get-Content struds_pipeline_log.txt -Tail 50
echo.
echo If this phase stalled, see design-projects/rajat-villa\jinalaya\STALL_GUIDE.md for what to send.

endlocal
exit /b %RC%
