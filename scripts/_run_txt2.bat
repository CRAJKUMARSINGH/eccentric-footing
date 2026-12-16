@echo off
cd /d E:\Rajkumar\eccentric-footing\struds-design-automation
python -m pytest tests/test_txt_patches.py -v > E:\Rajkumar\eccentric-footing\output\txt_patch_tests.txt 2>&1
