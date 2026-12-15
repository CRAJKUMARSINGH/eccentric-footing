Set-Location "e:\Rajkumar\eccentric-footing"

Write-Host "=== BASELINE (stashed) registry test ===" -ForegroundColor Cyan
python -m pytest "tests/test_components.py::test_registry_exposes_named_designers" -v
$reg_exit = $LASTEXITCODE

Write-Host "`n=== BASELINE staad generator routes ===" -ForegroundColor Cyan
python -m pytest "tests/test_staad_generator_routes.py" -v 2>&1
$staad_exit = $LASTEXITCODE

Write-Host "`n=== BASELINE footing dxf test ===" -ForegroundColor Cyan
python -m pytest -k "test_footing_dxf_accepts_only_closed_axis_aligned_rectangles" -v 2>&1
$dxf_exit = $LASTEXITCODE

Write-Host "`nregistry=$reg_exit  staad=$staad_exit  dxf=$dxf_exit"

Write-Host "`n=== Restoring stash ===" -ForegroundColor Cyan
git stash pop
