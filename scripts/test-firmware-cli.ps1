param([switch]$Compat)
$ErrorActionPreference = 'Stop'
if (-not $Compat -or $args.Count -ne 0) { throw "Expected -Compat" }
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $env:PYTHONUTF8 = '1'
    python -m unittest discover -s tests/firmware_package -v
    if ($LASTEXITCODE -ne 0) { exit 1 }
    python scripts/test-firmware-cli.py
    if ($LASTEXITCODE -ne 0) { exit 1 }
} finally {
    Pop-Location
}
