@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
    goto run
)
for /f "delims=" %%P in ('where.exe python.exe 2^>nul') do (
    echo %%P | findstr /i "WindowsApps" >nul
    if errorlevel 1 (
        "%%P" -c "import sys;sys.exit(sys.version_info[:2] < (3,11))" >nul 2>&1
        if not errorlevel 1 (
            set "PY=%%P"
            goto run
        )
    )
)
py -3 -c "import sys;sys.exit(sys.version_info[:2] < (3,11))" >nul 2>&1
if errorlevel 1 (
    echo Python 3.11+ required. Open report\index.html for the saved report.
    pause
    exit /b 1
)
py -3 evaluate.py
goto finish
:run
"%PY%" evaluate.py
:finish
if errorlevel 1 (
    echo Regression failed. Check the console and report.
    pause
    exit /b 1
)
if /i not "%~1"=="--no-open" start "" "report\index.html"
