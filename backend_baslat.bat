@echo off
chcp 65001 > nul
title Turkish LPR System - Backend
color 0A

echo ============================================
echo   BACKEND BASLATILIYOR
echo ============================================
echo.

cd /d "%~dp0backend"

echo Calisma dizini: %CD%
echo.

:: Check if server.py exists
if not exist "server.py" (
    echo [HATA] server.py bulunamadi!
    echo Lutfen dogru klasorde oldugunuzdan emin olun.
    pause
    exit /b 1
)

echo [OK] server.py bulundu
echo.
echo Backend baslatiliyor...
echo API: http://localhost:8001
echo Docs: http://localhost:8001/docs
echo.
echo Kapatmak icin CTRL+C basin veya pencereyi kapatin.
echo ============================================
echo.

python -m uvicorn server:app --host 0.0.0.0 --port 8001 --reload

if errorlevel 1 (
    echo.
    echo [HATA] Backend baslatilamadi!
    echo Olasi sebepler:
    echo - Python kutuphaneleri eksik (kurulum.bat calistirin)
    echo - MongoDB calismiyor
    echo - Port 8001 baska uygulama tarafindan kullaniliyor
    pause
)
