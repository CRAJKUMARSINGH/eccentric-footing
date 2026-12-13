@echo off
cd /d "E:\Rajkumar\eccentric-footing"
python scripts\patch_bld_sections.py > patch_out.txt 2>&1
echo DONE >> patch_out.txt
