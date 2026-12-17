param([switch]$SelfTest)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$buildArgs = @()
if ($SelfTest) { $buildArgs += '--selftest' }
& python (Join-Path $PSScriptRoot 'build-firmware-cli.py') @buildArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
