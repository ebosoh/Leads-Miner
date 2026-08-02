@echo off
cd /d "%~dp0"

echo ==================================================
echo      Google Maps Scraper Launcher
echo ==================================================

echo [1/3] Checking Python...
py --version
if %errorlevel% neq 0 (
    echo ERROR: Python is not recognized. Please install Python.
    pause
    exit /b
)

echo [2/3] Checking Dependencies...
py -c "import streamlit; print('Streamlit is installed.')"
if %errorlevel% neq 0 (
    echo WARNING: Streamlit not found. Attempting to install requirements...
    py -m pip install -r requirements.txt
)

echo Checking Playwright browsers...
py -m playwright install chromium

echo [3/3] Starting Application...
echo.
echo Launching Streamlit...
py -m streamlit run app.py --server.port 8002
if %errorlevel% neq 0 (
    echo.
    echo WARNING: Port 8002 may be in use. Trying port 8001...
    py -m streamlit run app.py --server.port 8001
)
if %errorlevel% neq 0 (
    echo.
    echo WARNING: Port 8001 also failed. Trying default available port...
    py -m streamlit run app.py
)

if %errorlevel% neq 0 (
    echo.
    echo ==================================================
    echo ERROR: The app crashed or failed to start.
    echo Error Code: %errorlevel%
    echo ==================================================
)

pause
