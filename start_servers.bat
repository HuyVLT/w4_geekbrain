@echo off
title GeekBrain Chatbot ^& Monitoring Servers
echo ========================================================
echo        STARTING GEEKBRAIN CHATBOT ^& MONITORING SERVICES
echo ========================================================

:: Change directory to the script's folder
cd /d "%~dp0"

:: Check port 8000 (monitoring API)
netstat -ano | findstr LISTENING | findstr :8000 > nul
if %errorlevel% equ 0 (
    echo [Monitoring API] Port 8000 is already in use. Skipping start...
) else (
    echo [Monitoring API] Starting on port 8000...
    start "GeekBrain Monitoring API" cmd /k "cd /d "%~dp0scripts" && uvicorn monitoring_api:app --port 8000"
)

:: Check port 5000 (chatbot backend)
netstat -ano | findstr LISTENING | findstr :5000 > nul
if %errorlevel% equ 0 (
    echo [Chatbot Backend] Port 5000 is already in use. Skipping start...
) else (
    echo [Chatbot Backend] Starting on port 5000...
    start "GeekBrain Chatbot Backend" cmd /k "cd /d "%~dp0" && python app.py"
)

echo ========================================================
echo [System] All servers launched.
echo [System] Close the individual terminal windows to stop.
echo ========================================================
pause
