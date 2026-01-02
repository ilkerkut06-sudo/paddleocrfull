@echo off
chcp 65001 > nul
title Turkish LPR System - Starting
color 0B

echo ============================================
echo   TURKISH LPR SYSTEM - BASLATILIYOR
echo ============================================
echo.

:: Create data directory for MongoDB
if not exist "%~dp0data\db" (
    echo [INFO] MongoDB data klasoru olusturuluyor...
    mkdir "%~dp0data\db"
)

:: Check if MongoDB is running
echo [1/3] MongoDB kontrolu...
tasklist /FI "IMAGENAME eq mongod.exe" 2>NUL | find /I "mongod.exe" >NUL
if %ERRORLEVEL%==0 (
    echo [OK] MongoDB zaten calisiyor
) else (
    echo [INFO] MongoDB baslatiliyor...
    start "MongoDB" /min mongod --dbpath="%~dp0data\db"
    echo       MongoDB baslatildi, 5 saniye bekleniyor...
    timeout /t 5 /nobreak > nul
    echo [OK] MongoDB baslatildi
)

:: Start Backend
echo [2/3] Backend baslatiliyor...
cd /d "%~dp0backend"
start "LPR Backend" cmd /k "python -m uvicorn server:app --host 0.0.0.0 --port 8001 --reload"
cd /d "%~dp0"
echo       Backend baslatildi, 5 saniye bekleniyor...
timeout /t 5 /nobreak > nul
echo [OK] Backend baslatildi (Port: 8001)

:: Start Frontend
echo [3/3] Frontend baslatiliyor...
cd /d "%~dp0frontend"
start "LPR Frontend" cmd /k "npm start"
cd /d "%~dp0"
echo       Frontend baslatildi, bekleniyor...
timeout /t 10 /nobreak > nul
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
echo Tarayiciniz otomatik acilacak...
timeout /t 3 /nobreak > nul
start http://localhost:3000
echo.
echo Durdurmak icin: durdur.bat
echo veya tum CMD pencerelerini kapatin.
echo.
pause
