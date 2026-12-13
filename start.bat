@echo off
setlocal EnableExtensions EnableDelayedExpansion

chcp 65001 >nul
title rasify
cd /d "%~dp0"

set "HOSTPORT=8765"
if exist ".env" (
  for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
    if /i "%%A"=="HOST_PORT" set "HOSTPORT=%%B"
  )
)

echo.
echo   rasify baslatiliyor...
echo.

where docker >nul 2>nul
if errorlevel 1 (
  echo   [HATA] Docker bulunamadi.
  echo          Kurulum icin README.md dosyasindaki 1. adima bak.
  echo.
  pause
  exit /b 1
)

docker info >nul 2>nul
if errorlevel 1 (
  echo   [HATA] Docker Desktop calismiyor.
  echo          Baslat menusunden Docker Desktop'i ac, hazir olmasini bekle
  echo          ve bu pencereyi tekrar calistir.
  echo.
  pause
  exit /b 1
)

rem Telefondan erisim / QR icin yerel IP'yi .env dosyasina yaz
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\set-lan-ip.ps1" >nul 2>nul

docker image inspect rasify:latest >nul 2>nul
if errorlevel 1 (
  echo   Ilk kurulum: imaj olusturuluyor, birkac dakika surebilir...
  docker compose build
  if errorlevel 1 (
    echo.
    echo   [HATA] Imaj olusturulamadi. Yukaridaki mesaji kontrol et.
    echo.
    pause
    exit /b 1
  )
)

docker compose up -d
if errorlevel 1 (
  echo.
  echo   [HATA] Uygulama baslatilamadi. Yukaridaki mesaji kontrol et.
  echo.
  pause
  exit /b 1
)

echo   Hazir: http://localhost:%HOSTPORT%
echo   Bu pencereyi kapatabilirsin (uygulama arka planda calisir).
ping -n 3 127.0.0.1 >nul
start "" "http://localhost:%HOSTPORT%"
