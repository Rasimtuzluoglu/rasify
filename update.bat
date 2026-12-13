@echo off
setlocal EnableExtensions

chcp 65001 >nul
title rasify - guncelle
cd /d "%~dp0"

echo.
echo   yt-dlp guncelleniyor (YouTube degisikliklerine karsi)...
echo.

docker info >nul 2>nul
if errorlevel 1 (
  echo   [HATA] Docker Desktop calismiyor.
  echo.
  pause
  exit /b 1
)

docker compose build --no-cache
if errorlevel 1 (
  echo.
  echo   [HATA] Guncelleme basarisiz.
  echo.
  pause
  exit /b 1
)

docker compose up -d --force-recreate
echo.
echo   Guncelleme tamam. Tarayicidan sayfayi yenile.
echo.
pause
