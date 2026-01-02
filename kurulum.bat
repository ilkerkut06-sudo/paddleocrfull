@echo off
chcp 65001 > nul
title Turkish LPR System - Installer
color 0A

echo ============================================
echo   TURKISH LPR SYSTEM - KURULUM / INSTALL
echo ============================================
echo.

:: Check Python
echo [1/4] Python kontrolu yapiliyor...
where python > nul 2>&1
if errorlevel 1 (
    echo [HATA] Python bulunamadi!
    echo Python 3.9+ yukleyin: https://www.python.org/downloads/
    echo Kurulum sirasinda "Add Python to PATH" secenegini isaretleyin!
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('python --version 2^>^&1') do echo [OK] %%i bulundu

:: Check Node.js
echo [2/4] Node.js kontrolu yapiliyor...
where node > nul 2>&1
if errorlevel 1 (
    echo [HATA] Node.js bulunamadi!
    echo Node.js 18+ yukleyin: https://nodejs.org/
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('node --version 2^>^&1') do echo [OK] Node.js %%i bulundu
echo.

:: Install Python dependencies
echo [3/4] Python kutuphaneleri yukleniyor...
echo       Bu islem birka dakika surebilir...
cd /d "%~dp0backend"
python -m pip install --upgrade pip --quiet
if errorlevel 1 (
    echo [HATA] pip guncellenemedi!
    pause
    exit /b 1
)
python -m pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo [HATA] Python kutuphaneleri yuklenemedi!
    pause
    exit /b 1
)
echo [OK] Python kutuphaneleri yuklendi
cd /d "%~dp0"

:: Install Node.js dependencies
echo [4/4] Node.js kutuphaneleri yukleniyor...
echo       Bu islem birka dakika surebilir...
cd /d "%~dp0frontend"
call npm install --legacy-peer-deps --quiet 2>nul
if errorlevel 1 (
    echo [UYARI] npm install uyarisi - devam ediliyor...
)
echo [OK] Node.js kutuphaneleri yuklendi
cd /d "%~dp0"

echo.
echo ============================================
echo   KURULUM TAMAMLANDI!
echo ============================================
echo.
echo ONEMLI: MongoDB kurulu olmalidir!
echo MongoDB indir: https://www.mongodb.com/try/download/community
echo.
echo Sistemi baslatmak icin: baslat.bat
echo Sistemi durdurmak icin: durdur.bat
echo.
pause
