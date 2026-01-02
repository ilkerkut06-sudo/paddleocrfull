@echo off
chcp 65001 > nul
title Turkish LPR System - MongoDB Check
color 0E

echo ============================================
echo   MONGODB KONTROL
echo ============================================
echo.

echo MongoDB servisi kontrol ediliyor...
sc query MongoDB > nul 2>&1
if %ERRORLEVEL%==0 (
    echo [OK] MongoDB Windows servisi olarak kurulu
    echo.
    echo Servis durumu:
    sc query MongoDB | find "STATE"
    echo.
    echo Servisi baslatmak icin: net start MongoDB
    echo Servisi durdurmak icin: net stop MongoDB
) else (
    echo [INFO] MongoDB Windows servisi olarak kurulu degil
    echo.
    echo Manuel calistirma icin:
    echo 1. MongoDB kurulum klasorunu bulun
    echo 2. bin klasorundeki mongod.exe dosyasini calistirin
    echo.
    echo Ornek: "C:\Program Files\MongoDB\Server\7.0\bin\mongod.exe" --dbpath="C:\data\db"
)

echo.
echo MongoDB indirme: https://www.mongodb.com/try/download/community
echo.
pause
