@echo off
chcp 65001 > nul
title Turkish LPR System - Frontend Fix
color 0E

echo ============================================
echo   FRONTEND SORUN GIDERME
echo ============================================
echo.

cd /d "%~dp0frontend"

echo [1/4] node_modules siliniyor...
if exist node_modules (
    rmdir /s /q node_modules
    echo [OK] node_modules silindi
) else (
    echo [INFO] node_modules zaten yok
)

echo [2/4] package-lock.json siliniyor...
if exist package-lock.json (
    del /f package-lock.json
    echo [OK] package-lock.json silindi
)

echo [3/4] npm cache temizleniyor...
call npm cache clean --force > nul 2>&1
echo [OK] Cache temizlendi

echo [4/4] Paketler yeniden yukleniyor...
echo       Bu islem 2-3 dakika surebilir...
call npm install --legacy-peer-deps
if errorlevel 1 (
    echo [HATA] Paket yukleme basarisiz!
    pause
    exit /b 1
)

echo.
echo ============================================
echo   TAMAMLANDI!
echo ============================================
echo.
echo Simdi baslat.bat dosyasini calistirin.
echo.
pause
