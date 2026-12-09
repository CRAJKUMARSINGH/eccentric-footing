#Requires -Version 5.1
$ErrorActionPreference = "Stop"

Write-Host "STRUDS install" -ForegroundColor Cyan

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { throw "Python 3.11+ required. Install from python.org and re-run." }
$v = & python -c "import sys;print('%d.%d'%sys.version_info[:2])"
if ([version]$v -lt [version]"3.11") { throw "Python $v found, 3.11+ required." }

if (-not (Test-Path .venv)) { python -m venv .venv }
$pyexe = ".venv\Scripts\python.exe"
$st = ".venv\Scripts\struds.exe"

& $pyexe -m pip install --upgrade pip --quiet
& $pyexe -m pip install -e ".[dev]" --quiet

# shim so `.\struds` works without activating
@'
@echo off
"%~dp0.venv\Scripts\struds.exe" %*
'@ | Set-Content -Encoding ASCII struds.cmd

Write-Host "`nPreflight:" -ForegroundColor Cyan
& $st doctor
$code = $LASTEXITCODE

if ($code -eq 2) {
    Write-Host "`nInstall completed with FAILING checks — fix them before building." -ForegroundColor Yellow
    exit 1
}
if ($code -eq 1) {
    Write-Host "`nInstall completed with warnings." -ForegroundColor Yellow
} else {
    Write-Host "`nInstall clean." -ForegroundColor Green
}

Write-Host @"

Next:
  .\struds apply fixtures\demo\instruction.txt --dry-run
  .\struds check fixtures\demo\instruction.txt --project P-1042 --rev R3
  .\struds render fixtures\demo\instruction.txt --project P-1042 --rev R3 --sheet COL_PLAN:ALL:A,B
  .\struds binder B fixtures\demo\instruction.txt --project P-1042 --rev R3 --title "Construction Issue Set" --approver "A. Singh"

Golden PDFs:
  `$env:STRUDS_GOLDEN="update"; pytest tests/golden
"@ -ForegroundColor DarkGray