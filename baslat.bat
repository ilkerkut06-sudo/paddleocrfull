@echo off
chcp 65001 > nul
title Turkish LPR System - Starting
color 0B

echo ============================================
echo   TURKISH LPR SYSTEM - BASLATILIYOR
echo ============================================
echo.

:: Check if MongoDB is running
echo [1/3] MongoDB kontrolu...
tasklist /FI "IMAGENAME eq mongod.exe" 2>NUL | find /I /N "mongod.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo [OK] MongoDB calisiyor
) else (
    echo [INFO] MongoDB baslatiliyor...
    start "MongoDB" mongod --dbpath="%~dp0data\db"
    if not exist "%~dp0data\db" mkdir "%~dp0data\db"
    timeout /t 3 /nobreak > nul
)

:: Start Backend
echo [2/3] Backend baslatiliyor...
cd backend
start "LPR Backend" cmd /c "python -m uvicorn server:app --host 0.0.0.0 --port 8001 --reload"
cd ..
timeout /t 5 /nobreak > nul
echo [OK] Backend baslatildi (Port: 8001)

:: Start Frontend
echo [3/3] Frontend baslatiliyor...
cd frontend
start "LPR Frontend" cmd /c "npm start"
cd ..
echo [OK] Frontend baslatildi (Port: 3000)

echo.
echo ============================================
echo   SISTEM BASLATILDI!
echo ============================================
echo.
echo Backend:  http://localhost:8001
echo Frontend: http://localhost:3000
echo API Docs: http://localhost:8001/docs
echo.
echo Tarayicinizda http://localhost:3000 adresini acin
echo.
echo Durdurmak icin: durdur.bat
echo.
pause
