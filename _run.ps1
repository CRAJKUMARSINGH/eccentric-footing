$ErrorActionPreference = 'Continue'
Set-Location "e:\Rajkumar\eccentric-footing\struds-design-automation"
$out = & python -B -m pytest tests/ -q --tb=line 2>&1
$out | Out-File "e:\Rajkumar\eccentric-footing\_test_result_ps.txt" -Encoding utf8
Write-Output "RC=$LASTEXITCODE"
$out | Select-Object -Last 10
