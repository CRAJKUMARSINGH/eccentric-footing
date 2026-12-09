@echo off
cd /d "C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING"
python patch_col_index.py > patch_out.txt 2>&1
echo DONE >> patch_out.txt
