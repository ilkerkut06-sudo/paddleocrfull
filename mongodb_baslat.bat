@echo off
chcp 65001 > nul
title Turkish LPR System - MongoDB
color 0E

echo ============================================
echo   MONGODB BASLATILIYOR
echo ============================================
echo.

:: Create data directory
if not exist "%~dp0data\db" (
    echo [INFO] Data klasoru olusturuluyor...
    mkdir "%~dp0data\db"
)

echo Data dizini: %~dp0data\db
echo.
echo MongoDB baslatiliyor...
echo.
echo Kapatmak icin CTRL+C basin veya pencereyi kapatin.
echo ============================================
echo.

mongod --dbpath="%~dp0data\db"

if errorlevel 1 (
    echo.
    echo [HATA] MongoDB baslatilamadi!
    echo.
    echo MongoDB kurulu mu kontrol edin:
    echo https://www.mongodb.com/try/download/community
    echo.
    echo MongoDB PATH'e eklenmis olmali.
    echo Veya tam yol ile calistirin:
    echo "C:\Program Files\MongoDB\Server\7.0\bin\mongod.exe" --dbpath="%~dp0data\db"
    pause
)
