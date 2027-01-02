@echo off
setlocal
cd /d "E:\Rajkumar\eccentric-footing" || exit /b 1
set "PATH=C:\STRUDWIN;%PATH%"
set "STRUDS_PROJECT=%CD%\design-projects\rajat-villa\input"
set "LOG=output\runs\20270102T035059Z\jinly-3-6.log"
echo === jinly live run (elevated) %DATE% %TIME% === >> "%LOG%"
python -u design-projects\rajat-villa\jinalaya\jinly_pipeline.py 2s --phase 3-6 --execute >> "%LOG%" 2>&1
set "RC=%errorlevel%"
echo === jinly live run exit %RC% %DATE% %TIME% === >> "%LOG%"
exit /b %RC%
