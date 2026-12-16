@echo off
REM ============================================================
REM  STRUDS Robotic Pipeline — ELEVATED LAUNCHER
REM  Double-click this file (or run from an Admin prompt) to
REM  run the STRUDS automation pipeline at Administrator level.
REM  A UAC prompt will appear — click Yes.
REM ============================================================
cd /d E:\Rajkumar\eccentric-footing
set PYTHONPATH=.

REM Check if already elevated
net session >nul 2>&1
if %errorlevel% == 0 (
    echo Already running as Administrator.
    goto :run
)

REM Not elevated -- re-launch this bat as Administrator
echo Requesting elevation (UAC prompt will appear)...
powershell -Command "Start-Process cmd -ArgumentList '/c cd /d E:\Rajkumar\eccentric-footing && set PYTHONPATH=. && python scripts\run_struds_robot.py --phase 0-6 > output\struds_robot_elevated.txt 2>&1 && pause' -Verb RunAs -WorkingDirectory 'E:\Rajkumar\eccentric-footing'"
echo Elevated process launched. Output: output\struds_robot_elevated.txt
goto :eof

:run
echo Running pipeline as Administrator...
python scripts\run_struds_robot.py --phase 0-6 > output\struds_robot_elevated.txt 2>&1
echo.
echo === RESULT ===
type output\struds_robot_elevated.txt
echo.
echo Done. Report: output\struds_robot_report.json
pause
