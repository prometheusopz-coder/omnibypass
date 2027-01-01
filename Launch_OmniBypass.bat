@echo off
chcp 65001 >nul
title OmniBypass v1.3 - Fast Race Launcher (@natlui)
cd /d "%~dp0"

if exist "%~dp0OmniBypass.exe" (
    start "" "%~dp0OmniBypass.exe" %*
    exit /b 0
)

where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "%~dp0OmniBypass.py" %*
    exit /b 0
)

where pyw >nul 2>&1
if %errorlevel%==0 (
    start "" pyw "%~dp0OmniBypass.py" %*
    exit /b 0
)

where python >nul 2>&1
if %errorlevel%==0 (
    python "%~dp0OmniBypass.py" %*
    if %errorlevel% neq 0 pause
    exit /b %errorlevel%
)

echo [ERROR] Python 3.10+ is required OR run Build_EXE.bat to build OmniBypass.exe.
pause
exit /b 1
