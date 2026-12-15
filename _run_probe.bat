@echo off
cd /d "e:\Rajkumar\eccentric-footing"
python _probe_xp.py > _probe_out.txt 2>&1
echo EXIT=%ERRORLEVEL%
