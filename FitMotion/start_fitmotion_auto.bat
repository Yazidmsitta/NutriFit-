@echo off
title FitMotion - Automatic Coach + Verified Pull-Up
cd /d "%~dp0"

echo ========================================================
echo    FitMotion Automatic Coach: verified pull-up enabled
echo ========================================================
echo Pull-up replaces shoulder press only after three strong confirmations.
echo Bench press remains UNKNOWN pending validation.
echo.

set AI_ALLOW_ANONYMOUS=1
set "PYTHONPATH=%CD%\.venv\Lib\site-packages"
set "AI_MODEL_PATH=%CD%\models\core_automatic_5ex_unknown.keras"
set "AI_SCALER_PATH=%CD%\artifacts\core_automatic_5ex_model\feature_scaler.pkl"
set "AI_LABEL_ENCODER_PATH=%CD%\artifacts\core_automatic_5ex_model\label_encoder.pkl"
set "AI_MODEL_VERSION=core_auto_5ex_pullup_disambiguated_v1"
set AI_PENN_SHADOW=1
set AI_PENN_ENABLE_PULLUP=1
set "AI_PENN_MODEL_PATH=%CD%\models\pullup_disambiguation_specialist.keras"
set "AI_PENN_SCALER_PATH=%CD%\artifacts\pullup_disambiguation_model\scaler.pkl"
set "AI_PENN_LABEL_ENCODER_PATH=%CD%\artifacts\pullup_disambiguation_model\label_encoder.pkl"

"C:\Users\admin\AppData\Local\Programs\Python\Python311\python.exe" -m uvicorn inference.main:app --host 0.0.0.0 --port 8000 --reload
pause
