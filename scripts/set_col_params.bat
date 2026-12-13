@echo off
cd /d "E:\Rajkumar\eccentric-footing"
python scripts\set_col_params.py > col_params_out.txt 2>&1
echo EXITCODE=%ERRORLEVEL% >> col_params_out.txt
