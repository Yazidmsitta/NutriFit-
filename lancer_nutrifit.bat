@echo off
rem ======================================================================
rem  NutriFit : lance les 3 parties en local, chacune dans sa fenetre.
rem    - Coach virtuel (FitMotion)     -> http://localhost:8000
rem    - Detection de repas            -> http://localhost:8001
rem    - Site (frontend Next.js)       -> http://localhost:3000
rem  Fermez une fenetre pour arreter le service correspondant.
rem ======================================================================
setlocal
set "ROOT=%~dp0"
set "ORIGINS=http://localhost:3000,http://127.0.0.1:3000"

rem --- Coach virtuel : FitMotion -----------------------------------------
if not exist "%ROOT%FitMotion\.venv\Scripts\python.exe" (
  echo [!] FitMotion : environnement Python absent. Voir FitMotion\README.md
) else (
  start "NutriFit - Coach virtuel (8000)" /D "%ROOT%FitMotion" cmd /k ^
    "set AI_ALLOW_ANONYMOUS=1&& set AI_CORS_ORIGINS=%ORIGINS%&& set AI_PENN_SHADOW=1&& set AI_PENN_ENABLE_PULLUP=1&& .venv\Scripts\python.exe -m uvicorn inference.main:app --host 127.0.0.1 --port 8000"
)

rem --- Detection de repas --------------------------------------------------
set "MEAL=%ROOT%DETECTION_REPAS\SmartNutriFit_FoodSeg"
if not exist "%MEAL%\.venv\Scripts\python.exe" (
  echo [!] Detection de repas : environnement Python absent.
) else (
  start "NutriFit - Detection de repas (8001)" /D "%MEAL%" cmd /k ^
    "set SMARTNUTRIFIT_DEVICE=cpu&& set NUTRIFIT_CORS_ORIGINS=%ORIGINS%&& .venv\Scripts\python.exe -m uvicorn smartnutrifit.api:app --host 127.0.0.1 --port 8001"
)

rem --- Frontend ------------------------------------------------------------
if not exist "%ROOT%FRONTEND\node_modules" (
  echo Installation des dependances du site (premiere fois)...
  pushd "%ROOT%FRONTEND" && call npm install && popd
)
start "NutriFit - Site (3000)" /D "%ROOT%FRONTEND" cmd /k "npm run dev"

echo.
echo Les services demarrent. Ouvrez http://localhost:3000 dans votre navigateur.
echo (Le coach met ~20 s a charger son modele, la detection de repas ~30 s.)
timeout /t 8 >nul
start "" http://localhost:3000
endlocal
