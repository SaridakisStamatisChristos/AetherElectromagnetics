param([string]$Wheelhouse = "", [string]$Python = "python")
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
& $Python -c 'import sys; assert sys.version_info[:2] in ((3,11),(3,12)), "use Python 3.11 or 3.12"'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $Python -m venv (Join-Path $Root ".venv")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$Exe = Join-Path $Root ".venv\Scripts\python.exe"
if ($Wheelhouse) {
  $House = (Resolve-Path $Wheelhouse).Path
  & $Exe -m pip install --no-index --find-links $House --require-hashes -r (Join-Path $House "requirements.lock")
} else { & $Exe -m pip install $Root }
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $Exe -m aetherelectromagnetics.cli doctor --json
exit $LASTEXITCODE
