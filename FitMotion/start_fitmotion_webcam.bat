@echo off
title FitMotion - Automatic Webcam Coach
cd /d "%~dp0"

echo ========================================================
echo      FitMotion Automatic Coach - OBS Camera Test
echo ========================================================
echo The exercise is detected automatically after 45 pose frames.
echo.

set "PYTHONPATH=%CD%\.venv\Lib\site-packages"
"C:\Users\admin\AppData\Local\Programs\Python\Python311\python.exe" run_webcam_test.py --auto-detect --camera-index 1 --max-fps 10 --frame-width 640
pause
