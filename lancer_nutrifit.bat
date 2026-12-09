@echo off
rem Raccourci : lance tout NutriFit (site + coach + detection de repas)
rem dans ce terminal. Equivalent a "npm run dev" a la racine du projet.
cd /d "%~dp0"
if not exist "node_modules" call npm install
npm run dev
