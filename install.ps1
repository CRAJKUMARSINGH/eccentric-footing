# STRUDWIN desktop preflight and local console setup.
Set-Location -LiteralPath $PSScriptRoot
python -c "import sys; sys.exit(sys.version_info < (3, 11))"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Python 3.11 or later is required."
    exit 1
}

python -m pip install -e '.[desktop,collections]'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

python -m struds.cli check fixtures/sample_valid.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# Record the solver binary hash so the pin and the machine cannot drift.
# Best-effort: a machine without STRUDWIN simply leaves solver_pins.json unchanged.
python tools/pin_solver.py --all
if ($LASTEXITCODE -eq 0) { Write-Host "solver pin recorded in solver_pins.json" }
else { Write-Host "solver not resolved; solver_pins.json unchanged" }

Write-Host "Run python run_struds_pipeline.py for a read-only desktop preflight."
Write-Host "Run python app_server.py for the local STRUDS app with drawing intake and report review."
