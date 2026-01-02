@echo off
chcp 65001 > nul
title Turkish LPR System
color 0F

echo ============================================
echo   TURKISH LPR SYSTEM - HIZLI BASLAT
echo ============================================
echo.
echo [INFO] SQLite veritabani - MongoDB gerekmiyor!
echo.
echo Bu script 2 pencere acacak:
echo   1. Backend (API - Port 8001)
echo   2. Frontend (Web - Port 3000)
echo.
echo Devam etmek icin bir tusa basin...
pause > nul

echo.
echo [1/2] Backend baslatiliyor...
start "LPR Backend" cmd /k ""%~dp0backend_baslat.bat""

echo       Backend baslatildi, 5 saniye bekleniyor...
timeout /t 5 /nobreak > nul

echo [2/2] Frontend baslatiliyor...
start "LPR Frontend" cmd /k ""%~dp0frontend_baslat.bat""

echo.
echo ============================================
echo   SISTEM BASLATILDI
echo ============================================
echo.
echo Tarayici 10 saniye sonra acilacak...
timeout /t 10 /nobreak > nul
start http://localhost:3000

echo.
echo Servisler:
echo   Backend:  http://localhost:8001
echo   Frontend: http://localhost:3000
echo   API Docs: http://localhost:8001/docs
echo.
echo Veritabani: backend/lpr_database.db (SQLite)
echo.
echo Durdurmak icin CMD pencerelerini kapatin.
echo.
pause
