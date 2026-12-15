@echo off
cd /d "e:\Rajkumar\eccentric-footing"
python -m pytest tests/test_footing_drafting.py tests/test_footing_drafting_props.py -v --tb=short 2>&1 > _pytest_full.txt
echo EXIT=%ERRORLEVEL%
