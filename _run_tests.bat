@echo off
cd /d "e:\Rajkumar\eccentric-footing\struds-design-automation"
python -B -m pytest tests/ -q --tb=line
