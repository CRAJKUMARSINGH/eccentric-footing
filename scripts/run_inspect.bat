@echo off
cd /d "E:\Rajkumar\eccentric-footing"
python scripts\inspect_bld.py > inspect_out.txt 2>&1
echo DONE >> inspect_out.txt
