param(
    [Parameter(Position=0)] [string]$Stage = 'smoke',
    [Parameter(Position=1)] [string]$Run = 'local'
)
$ErrorActionPreference = 'Stop'
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) { $Python = 'python' }
& $Python -B (Join-Path $PSScriptRoot 'src\workflow.py') $Stage --run $Run
exit $LASTEXITCODE
