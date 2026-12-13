@echo off
cd /d "E:\Rajkumar\eccentric-footing"
python scripts\direct_fix.py > direct_fix_out.txt 2>&1
echo DONE >> direct_fix_out.txt
