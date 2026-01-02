@echo off
chcp 65001 > nul
title Turkish LPR System - Installer
color 0A

echo ============================================
echo   TURKISH LPR SYSTEM - KURULUM / INSTALL
echo ============================================
echo.

:: Check Python
echo [1/5] Python kontrolu yapiliyor...
python --version > nul 2>&1
if errorlevel 1 (
    echo [HATA] Python bulunamadi!
    echo Python 3.9+ yukleyin: https://www.python.org/downloads/
    pause
    exit /b 1
)
echo [OK] Python bulundu

:: Check Node.js
echo [2/5] Node.js kontrolu yapiliyor...
node --version > nul 2>&1
if errorlevel 1 (
    echo [HATA] Node.js bulunamadi!
    echo Node.js 18+ yukleyin: https://nodejs.org/
    pause
    exit /b 1
)
echo [OK] Node.js bulundu

:: Check MongoDB
echo [3/5] MongoDB kontrolu yapiliyor...
mongod --version > nul 2>&1
if errorlevel 1 (
    echo [UYARI] MongoDB bulunamadi! Manuel kurulum gerekli.
    echo MongoDB yukleyin: https://www.mongodb.com/try/download/community
) else (
    echo [OK] MongoDB bulundu
)
echo.

:: Install Python dependencies
echo [4/5] Python kutuphaneleri yukleniyor...
cd backend
python -m pip install --upgrade pip > nul 2>&1
pip install -r requirements.txt
if errorlevel 1 (
    echo [HATA] Python kutuphaneleri yuklenemedi!
    pause
    exit /b 1
)
echo [OK] Python kutuphaneleri yuklendi
cd ..

:: Install Node.js dependencies
echo [5/5] Node.js kutuphaneleri yukleniyor...
cd frontend
call npm install --legacy-peer-deps
if errorlevel 1 (
    echo [HATA] Node.js kutuphaneleri yuklenemedi!
    pause
    exit /b 1
)
echo [OK] Node.js kutuphaneleri yuklendi
cd ..

echo.
echo ============================================
echo   KURULUM TAMAMLANDI!
echo ============================================
echo.
echo Sistemi baslatmak icin: baslat.bat
echo Sistemi durdurmak icin: durdur.bat
echo.
pause
