@echo off
setlocal EnableExtensions

chcp 65001 >nul
title rasify - kurulum
cd /d "%~dp0"

set "APP_DIR=%USERPROFILE%\rasify"
set "ZIP=%TEMP%\rasify-main.zip"
set "TMPDIR=%TEMP%\rasify-kurulum"
set "URL=https://github.com/Rasimtuzluoglu/rasify/archive/refs/heads/main.zip"

echo.
echo   rasify kurulumu
echo   ===============
echo.

rem Bu dosya proje klasorunun icindeyse kurulum gerekmez
if exist "%~dp0docker-compose.yml" (
  echo   Proje klasoru bulundu, kurulum atlaniyor.
  call "%~dp0start.bat"
  exit /b 0
)

rem 1) Docker var mi?
where docker >nul 2>nul
if errorlevel 1 goto :no_docker

rem 2) Docker calisiyor mu? Degilse baslatmayi dene
docker info >nul 2>nul
if not errorlevel 1 goto :docker_ok

echo   Docker Desktop baslatiliyor, lutfen bekle...
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
  start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
)
if exist "%ProgramFiles(x86)%\Docker\Docker\Docker Desktop.exe" (
  start "" "%ProgramFiles(x86)%\Docker\Docker\Docker Desktop.exe"
)
for /l %%i in (1,1,45) do (
  ping -n 2 127.0.0.1 >nul
  docker info >nul 2>nul
  if not errorlevel 1 goto :docker_ok
)
goto :docker_down

:docker_ok
echo   Docker hazir.
echo.

rem 3) Dosyalari indir
echo   Dosyalar indiriliyor...
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -Uri '%URL%' -OutFile '%ZIP%' -UseBasicParsing -TimeoutSec 180; exit 0 } catch { exit 1 }"
if errorlevel 1 goto :download_error

if exist "%TMPDIR%" rd /s /q "%TMPDIR%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%ZIP%' -DestinationPath '%TMPDIR%' -Force"
if errorlevel 1 goto :extract_error

rem 4) Dosyalari kalici klasore tasi (.env ve data korunur)
if not exist "%APP_DIR%" mkdir "%APP_DIR%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$src = Get-ChildItem '%TMPDIR%' -Directory | Select-Object -First 1; if (-not $src) { exit 1 }; Copy-Item -Path (Join-Path $src.FullName '*') -Destination '%APP_DIR%' -Recurse -Force; exit 0"
if errorlevel 1 goto :extract_error
rd /s /q "%TMPDIR%" >nul 2>nul
del /q "%ZIP%" >nul 2>nul
echo   Dosyalar hazir: %APP_DIR%
echo.

rem 5) Masaustu kisayolu
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'rasify.lnk')); $lnk.TargetPath = '%APP_DIR%\start.bat'; $lnk.WorkingDirectory = '%APP_DIR%'; $lnk.IconLocation = '%SystemRoot%\System32\shell32.dll,137'; $lnk.Description = 'rasify - YouTube to MP3'; $lnk.Save(); exit 0" >nul 2>nul

rem 6) Varsa hazir imaji yukle (cevrimdisi kurulum)
if exist "%~dp0rasify-image.tar" (
  echo   Hazir imaj yukleniyor...
  docker load -i "%~dp0rasify-image.tar"
  echo.
)

rem 7) Baslat (ilk seferde imaj derlenir)
cd /d "%APP_DIR%"
call start.bat

echo.
echo   Kurulum tamamlandi.
echo   Masaustundeki "rasify" kisayolu ile her zaman acabilirsin.
echo.
pause
exit /b 0

:no_docker
echo   [HATA] Docker Desktop bulunamadi.
echo.
echo   1) Acilacak sayfadan Docker Desktop'i indir ve kur.
echo   2) Kurulumda "Use WSL 2" secenegini isaretli birak.
echo   3) Bilgisayari yeniden baslat.
echo   4) Bu dosyayi tekrar calistir.
echo.
start "" "https://www.docker.com/products/docker-desktop/"
pause
exit /b 1

:docker_down
echo   [HATA] Docker Desktop baslatilamadi.
echo          Baslat menusunden ac, hazir olmasini bekle ve tekrar dene.
echo.
pause
exit /b 1

:download_error
echo   [HATA] Dosyalar indirilemedi. Internet baglantisini kontrol et.
echo.
pause
exit /b 1

:extract_error
echo   [HATA] Dosyalar acilamadi. Tekrar dene.
echo.
pause
exit /b 1
