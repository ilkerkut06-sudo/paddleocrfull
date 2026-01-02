@echo off
chcp 65001 > nul
title Turkish LPR System - Stopping
color 0C

echo ============================================
echo   TURKISH LPR SYSTEM - DURDURULUYOR
echo ============================================
echo.

:: Stop Node.js (Frontend)
echo [1/3] Frontend durduruluyor...
taskkill /F /FI "WINDOWTITLE eq LPR Frontend*" > nul 2>&1
taskkill /F /IM node.exe > nul 2>&1
echo [OK] Frontend durduruldu

:: Stop Python (Backend)
echo [2/3] Backend durduruluyor...
taskkill /F /FI "WINDOWTITLE eq LPR Backend*" > nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| find ":8001" ^| find "LISTENING"') do taskkill /F /PID %%a > nul 2>&1
echo [OK] Backend durduruldu

:: Optionally stop MongoDB
echo [3/3] MongoDB...
set /p stopMongo="MongoDB'yi de durdurmak ister misiniz? (E/H): "
if /I "%stopMongo%"=="E" (
    taskkill /F /IM mongod.exe > nul 2>&1
    echo [OK] MongoDB durduruldu
) else (
    echo [INFO] MongoDB calismaya devam ediyor
)

echo.
echo ============================================
echo   SISTEM DURDURULDU!
echo ============================================
echo.
echo Yeniden baslatmak icin: baslat.bat
echo.
pause
