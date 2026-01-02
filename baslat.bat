@echo off
chcp 65001 > nul
title Turkish LPR System
color 0F

echo ============================================
echo   TURKISH LPR SYSTEM - HIZLI BASLAT
echo ============================================
echo.
echo Bu script 3 pencere acacak:
echo   1. MongoDB
echo   2. Backend (API)
echo   3. Frontend (Web)
echo.
echo Devam etmek icin bir tusa basin...
pause > nul

echo.
echo [1/3] MongoDB baslatiliyor...
start "MongoDB" cmd /k ""%~dp0mongodb_baslat.bat""
timeout /t 3 /nobreak > nul

echo [2/3] Backend baslatiliyor...
start "Backend" cmd /k ""%~dp0backend_baslat.bat""
timeout /t 5 /nobreak > nul

echo [3/3] Frontend baslatiliyor...
start "Frontend" cmd /k ""%~dp0frontend_baslat.bat""

echo.
echo ============================================
echo   TUM SERVISLER BASLATILDI
echo ============================================
echo.
echo Tarayici aciliyor...
timeout /t 8 /nobreak > nul
start http://localhost:3000

echo.
echo Servisler:
echo   MongoDB:  Ayri pencerede calisiyor
echo   Backend:  http://localhost:8001
echo   Frontend: http://localhost:3000
echo.
echo Durdurmak icin tum CMD pencerelerini kapatin.
echo.
pause
