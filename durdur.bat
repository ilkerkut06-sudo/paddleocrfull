@echo off
chcp 65001 > nul
title Durdur
color 0C

echo Sistem durduruluyor...

taskkill /F /FI "WINDOWTITLE eq LPR Backend*" > nul 2>&1
taskkill /F /FI "WINDOWTITLE eq LPR Frontend*" > nul 2>&1

for /f "tokens=5" %%a in ('netstat -aon ^| find ":8001" ^| find "LISTENING" 2^>nul') do (
    taskkill /F /PID %%a > nul 2>&1
)

for /f "tokens=5" %%a in ('netstat -aon ^| find ":3000" ^| find "LISTENING" 2^>nul') do (
    taskkill /F /PID %%a > nul 2>&1
)

echo [OK] Sistem durduruldu.
pause
