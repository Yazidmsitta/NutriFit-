param(
    [string]$Python = '',
    [ValidateSet('trained', 'legacy')][string]$Recognition = 'trained',
    [string]$Device = 'cuda:0',
    [string]$Model = '',
    [int]$Port = 8768,
    [switch]$DemoChickenOnly,
    [switch]$DemoSalmonOnly
)
$ErrorActionPreference = 'Stop'
if (-not $Python) { $Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $Python)) { throw 'Python introuvable : préparer .venv ou fournir -Python.' }
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) { throw "Le port $Port est déjà occupé. Aucun serveur arrêté." }
$arguments = @('-B', (Join-Path $PSScriptRoot 'analyse_nutrition.py'), '--photo-workflow', '--port', "$Port", '--device', $Device, '--validation', (Join-Path $PSScriptRoot 'examples\manual_portions.json'))
if ($Model) {
    $modelPath = if ([IO.Path]::IsPathRooted($Model)) { $Model } else { Join-Path $PSScriptRoot $Model }
    if (-not (Test-Path -LiteralPath $modelPath)) { throw 'Checkpoint absent. Aucun serveur lancé.' }
    $arguments += @('--model', $modelPath)
}
if ($DemoChickenOnly) { $arguments += '--demo-chicken-only' }
if ($DemoSalmonOnly) { $arguments += '--demo-salmon-only' }
$env:SMARTNUTRIFIT_RECOGNITION = $Recognition
Push-Location $PSScriptRoot
try { & $Python @arguments; if ($LASTEXITCODE -ne 0) { throw "Serveur arrêté avec le code $LASTEXITCODE" } }
finally { Pop-Location }
