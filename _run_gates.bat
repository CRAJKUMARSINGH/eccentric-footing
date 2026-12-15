@echo off
python -m pytest tests/test_generator_strap.py tests/test_gate_footing.py -q --tb=line > gates_out.txt 2>&1
echo EXIT=%ERRORLEVEL% >> gates_out.txt
