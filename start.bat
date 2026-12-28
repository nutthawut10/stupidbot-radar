@echo off
chcp 65001 >nul
title StupidBot Radar v1.1.0
echo ============================================================
echo   StupidBot Radar v1.1.0 — Starting Local Web Studio...
echo   Zero Trading API Key Required! 100%% Safe Public Scanner
echo ============================================================
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3.10+ not found. Please install Python or use StupidBot_Radar_v1.1.0.exe!
    pause
    exit /b 1
)

python -c "import fastapi, uvicorn, numpy, httpx, certifi" >nul 2>&1
if errorlevel 1 (
    echo [Setup] Installing required packages...
    python -m pip install -r requirements.txt
)

python launcher.py %*
pause
