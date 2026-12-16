@echo off
cd /d E:\Rajkumar\eccentric-footing\struds-design-automation
python -m pytest tests/test_txt_patches.py -v 2>&1 > ..\output\txt_patch_tests.txt
type ..\output\txt_patch_tests.txt
