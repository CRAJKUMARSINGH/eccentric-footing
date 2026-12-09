# STRUDS — one-command Windows setup
# Usage: powershell -ExecutionPolicy Bypass -File install.ps1

Write-Host "STRUDS Setup" -ForegroundColor Cyan

# Check Python
$py = python --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Python not found. Install Python 3.11+ from python.org" -ForegroundColor Red
    exit 1
}
Write-Host "Python: $py" -ForegroundColor Green

# Install dependencies
Write-Host "Installing dependencies..."
pip install lark reportlab flask -q
if ($LASTEXITCODE -ne 0) { Write-Host "pip install failed" -ForegroundColor Red; exit 1 }

# Install struds in editable mode
if (Test-Path "pyproject.toml") {
    pip install -e . -q
}

# Smoke test parser
Write-Host "Running smoke test..."
python -c "import sys; sys.path.insert(0, 'src'); from struds.parser import parse_safe; t,e = parse_safe('COLUMN C1 size=230x300 grade=M25 steel=Fe415 from=+0.000 to=+3.000 grid=A1 group=CG-1 zone=Z3'); print('Parser OK' if not e else f'FAIL: {e}')"

Write-Host ""
Write-Host "Setup complete. Run:" -ForegroundColor Green
Write-Host "  python app_server.py        -- start the web console at http://localhost:5000"
Write-Host "  struds parse fixtures/rajat_villa.txt  -- parse the RAJAT VILLA fixture"
Write-Host "  python generate_binder_a.py -- build Binder A PDF"
Write-Host "  python generate_binder_b.py -- build Binder B PDF"
