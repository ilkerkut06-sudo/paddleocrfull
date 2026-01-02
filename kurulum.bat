@echo off
chcp 65001 > nul
title Turkish LPR System - Kurulum
color 0A

echo ============================================
echo   TURKISH LPR SYSTEM - KURULUM
echo ============================================
echo.
echo [INFO] SQLite veritabani - MongoDB gerekmiyor!
echo.

:: Check Python
echo [1/3] Python kontrolu...
where python > nul 2>&1
if errorlevel 1 (
    echo [HATA] Python bulunamadi!
    echo Python yukleyin: https://www.python.org/downloads/
    echo "Add Python to PATH" secenegini isaretleyin!
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('python --version 2^>^&1') do echo [OK] %%i

:: Check Node.js
echo [2/3] Node.js kontrolu...
where node > nul 2>&1
if errorlevel 1 (
    echo [HATA] Node.js bulunamadi!
    echo Node.js yukleyin: https://nodejs.org/
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('node --version 2^>^&1') do echo [OK] Node.js %%i
echo.

:: Install Python packages
echo [3/3] Python paketleri yukleniyor...
echo       (Bu islem 2-5 dakika surebilir)
cd /d "%~dp0backend"
python -m pip install --upgrade pip --quiet 2>nul
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [HATA] Python paketleri yuklenemedi!
    pause
    exit /b 1
)
echo [OK] Python paketleri yuklendi
cd /d "%~dp0"

echo.
echo ============================================
echo   KURULUM TAMAMLANDI!
echo ============================================
echo.
echo Sistemi baslatmak icin: baslat.bat
echo.
pause
