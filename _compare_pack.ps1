$PACK = "CODE-JUNCTION\auto-struct-deploy-pack"
$pairs = @(
  ("$PACK\code\src\struds\staad_generators.py", "src\struds\staad_generators.py"),
  ("$PACK\code\src\struds\staad_openstaad.py",  "src\struds\staad_openstaad.py"),
  ("$PACK\code\src\struds\cli.py",              "src\struds\cli.py"),
  ("$PACK\code\src\struds\ir.py",               "src\struds\ir.py"),
  ("$PACK\code\src\struds\components\staircase.py",  "src\struds\components\staircase.py"),
  ("$PACK\code\src\struds\components\liftwell.py",   "src\struds\components\liftwell.py"),
  ("$PACK\code\src\struds\components\shear_wall.py", "src\struds\components\shear_wall.py"),
  ("$PACK\code\src\struds\components\two_column.py", "src\struds\components\two_column.py"),
  ("$PACK\code\src\struds\components\__init__.py",   "src\struds\components\__init__.py")
)
foreach ($p in $pairs) {
  $aHash = (Get-FileHash $p[0] -Algorithm SHA256).Hash
  $bHash = (Get-FileHash $p[1] -Algorithm SHA256).Hash
  $status = if ($aHash -eq $bHash) { "SAME  " } else { "DIFFER" }
  $alines = (Get-Content $p[0]).Count
  $blines = (Get-Content $p[1]).Count
  $fname = [IO.Path]::GetFileName($p[0])
  Write-Output "$status  pack=${alines}L  repo=${blines}L  $fname"
}
