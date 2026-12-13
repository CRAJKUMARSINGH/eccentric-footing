@echo off
cd /d "C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING"
python set_col_params.py > col_params_out.txt 2>&1
echo EXITCODE=%ERRORLEVEL% >> col_params_out.txt
