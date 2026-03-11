@echo off
REM Quick Start Script for Deepfake Detection System (Windows)
REM This script automatically sets up and runs the system

echo.
echo ========================================================
echo  DEEPFAKE DETECTION SYSTEM - QUICK START
echo ========================================================
echo.

REM Check Python installation
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/4] Checking Python installation...
python --version
echo.

REM Check/Install dependencies
echo [2/4] Installing dependencies...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo ERROR: Failed to install dependencies
    echo Run manually: pip install -r requirements.txt
    pause
    exit /b 1
)
echo Dependencies installed successfully!
echo.

REM Create necessary directories
echo [3/4] Creating project directories...
if not exist "data\raw\real" mkdir data\raw\real
if not exist "data\raw\fake" mkdir data\raw\fake
if not exist "uploads" mkdir uploads
if not exist "logs" mkdir logs
echo Directories created!
echo.

REM Start the API server
echo [4/4] Starting API server...
echo.
echo ========================================================
echo  API Server is starting...
echo  
echo  Once running, open your browser and go to:
echo  http://localhost:8000
echo
echo  API Documentation: http://localhost:8000/docs
echo
echo  Press Ctrl+C to stop the server
echo ========================================================
echo.

python -m api.main

pause
