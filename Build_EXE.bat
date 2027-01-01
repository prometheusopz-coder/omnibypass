@echo off
chcp 65001 >nul
title OmniBypass v1.3 - EXE Builder (@natlui)
cd /d "%~dp0"

where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found in PATH.
    pause
    exit /b 1
)

python -m pip show pyinstaller >nul 2>&1
if %errorlevel% neq 0 (
    python -m pip install --upgrade pyinstaller
    if %errorlevel% neq 0 pause & exit /b 1
)

python -m PyInstaller --noconfirm --clean --onefile --windowed --name "OmniBypass" "%~dp0OmniBypass.py"
if %errorlevel% neq 0 pause & exit /b 1

copy /Y "%~dp0dist\OmniBypass.exe" "%~dp0OmniBypass.exe" >nul
rmdir /S /Q "%~dp0build" 2>nul
rmdir /S /Q "%~dp0dist" 2>nul
del /Q "%~dp0OmniBypass.spec" 2>nul

echo [SUCCESS] OmniBypass.exe v1.3 is ready!
pause
