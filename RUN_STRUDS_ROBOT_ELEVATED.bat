@echo off
REM ============================================================
REM  STRUDS Robotic Pipeline - ELEVATED LAUNCHER
REM  Run as Administrator (double-click or from Admin prompt).
REM  UAC prompt will appear - click Yes.
REM  Results -> output\struds_robot_elevated.txt
REM ============================================================
cd /d E:\Rajkumar\eccentric-footing
set PYTHONPATH=E:\Rajkumar\eccentric-footing

REM Check elevation
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Requesting UAC elevation...
    powershell -Command "Start-Process cmd -ArgumentList '/c cd /d E:\Rajkumar\eccentric-footing && set PYTHONPATH=E:\Rajkumar\eccentric-footing && python scripts\run_struds_robot.py --phase 0-6 > output\struds_robot_elevated.txt 2>&1 && echo. >> output\struds_robot_elevated.txt && echo DONE >> output\struds_robot_elevated.txt' -Verb RunAs -WorkingDirectory 'E:\Rajkumar\eccentric-footing'"
    echo Elevated process launched.
    echo Check: output\struds_robot_elevated.txt
    timeout /t 5
    goto :eof
)

echo Running as Administrator...
python scripts\run_struds_robot.py --phase 0-6 > output\struds_robot_elevated.txt 2>&1
echo.
type output\struds_robot_elevated.txt
echo.
echo Done. See output\struds_robot_elevated.txt and output\struds_robot_report.json
pause
