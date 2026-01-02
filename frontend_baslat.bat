@echo off
chcp 65001 > nul
title Turkish LPR System - Frontend
color 0B

echo ============================================
echo   FRONTEND BASLATILIYOR
echo ============================================
echo.

cd /d "%~dp0frontend"

echo Calisma dizini: %CD%
echo.

:: Check if package.json exists
if not exist "package.json" (
    echo [HATA] package.json bulunamadi!
    echo Lutfen dogru klasorde oldugunuzdan emin olun.
    pause
    exit /b 1
)

echo [OK] package.json bulundu
echo.
echo Frontend baslatiliyor...
echo URL: http://localhost:3000
echo.
echo Kapatmak icin CTRL+C basin veya pencereyi kapatin.
echo ============================================
echo.

npm start

if errorlevel 1 (
    echo.
    echo [HATA] Frontend baslatilamadi!
    echo frontend_onar.bat dosyasini calistirin.
    pause
)
