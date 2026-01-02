@echo off
chcp 65001 > nul
title Turkish LPR System - Backend
color 0A

echo ============================================
echo   BACKEND BASLATILIYOR (SQLite)
echo ============================================
echo.

cd /d "%~dp0backend"

echo Calisma dizini: %CD%
echo.

if not exist "server.py" (
    echo [HATA] server.py bulunamadi!
    pause
    exit /b 1
)

echo [OK] server.py bulundu
echo [INFO] SQLite veritabani kullaniliyor (MongoDB gerekmiyor)
echo.
echo Backend baslatiliyor...
echo API: http://localhost:8001
echo Docs: http://localhost:8001/docs
echo.
echo Kapatmak icin CTRL+C basin.
echo ============================================
echo.

python -m uvicorn server:app --host 0.0.0.0 --port 8001 --reload

if errorlevel 1 (
    echo.
    echo [HATA] Backend baslatilamadi!
    echo kurulum.bat dosyasini calistirdiginizdan emin olun.
    pause
)
