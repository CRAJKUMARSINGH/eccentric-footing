@echo off
cd /d "C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING"
python inspect_bld.py > inspect_out.txt 2>&1
echo DONE >> inspect_out.txt
