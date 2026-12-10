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

Write-Host "Run python run_struds_pipeline.py for a read-only desktop preflight."
Write-Host "Run python app_server.py for the local STRUDS app with drawing intake and report review."
