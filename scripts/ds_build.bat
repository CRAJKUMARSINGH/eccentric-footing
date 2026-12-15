@echo off
cd /d E:\Rajkumar\eccentric-footing
python scripts\run_ds_build.py > output\ds_build_log.txt 2>&1
type output\ds_build_log.txt
