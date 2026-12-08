param(
    [string]$Python = '',
    [ValidateSet('trained', 'legacy')][string]$Recognition = 'trained',
    [int]$Port = 8768,
    [switch]$DemoChickenOnly,
    [switch]$DemoSalmonOnly
)
$ErrorActionPreference = 'Stop'
if (-not $Python) { $Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $Python)) { throw 'Python introuvable : utilisez -Python avec un environnement existant ou préparez .venv.' }
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) { throw "Le port $Port est déjà occupé. Aucun doublon démarré." }
$arguments = @('-B', 'analyse_nutrition.py', '--photo-workflow', '--port', "$Port", '--device', 'cuda:0', '--validation', 'examples/manual_portions.json')
if ($DemoChickenOnly) { $arguments += '--demo-chicken-only' }
if ($DemoSalmonOnly) { $arguments += '--demo-salmon-only' }
$env:SMARTNUTRIFIT_RECOGNITION = $Recognition
Push-Location $PSScriptRoot
try { & $Python @arguments; if ($LASTEXITCODE -ne 0) { throw "Serveur arrêté avec le code $LASTEXITCODE" } }
finally { Pop-Location }
