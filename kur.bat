@echo off
chcp 65001 >nul
title Borsa ^& Fon Analiz - Kurulum
cd /d "%~dp0"
set "HEDEF=%LOCALAPPDATA%\BorsaFonAnaliz"
set "PY=%HEDEF%\venv\Scripts\python.exe"
echo ============================================
echo   Borsa ^& Fon Analiz - Kurulum
echo   Kutuphaneler OneDrive DISINA kurulur:
echo   %HEDEF%
echo ============================================
where python >nul 2>nul
if errorlevel 1 (
  echo Python bulunamadi. https://www.python.org/downloads/ adresinden Python 3.11+ kurun.
  echo Kurulumda "Add python.exe to PATH" kutusunu isaretleyin.
  pause
  exit /b
)
if not exist "%PY%" (
  echo [1/4] Izole ortam olusturuluyor...
  python -m venv "%HEDEF%\venv"
  if errorlevel 1 ( pause & exit /b )
)
echo [2/4] Kutuphaneler kuruluyor ^(ilk kurulumda birkac dakika^)...
"%PY%" -m pip install --upgrade pip -q
"%PY%" -m pip install --only-binary=:all: -r requirements.txt
if errorlevel 1 ( echo Kurulum basarisiz. & pause & exit /b )
copy /y requirements.txt "%HEDEF%\kurulu.txt" >nul
echo [3/4] Indirme onbellegi temizleniyor ^(yer acmak icin^)...
"%PY%" -m pip cache purge >nul 2>nul
python -m pip cache purge >nul 2>nul
echo [4/4] Masaustu ve Baslat menusu kisayolu olusturuluyor...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0kisayol.ps1" -Hedef "%HEDEF%" -Klasor "%~dp0."
if exist ".venv" (
  echo.
  echo Eski kurulum klasoru ^(.venv^) OneDrive icinde yaklasik 400-500 MB yer kapliyor.
  echo Artik kullanilmiyor. Icinde sadece indirilmis kutuphaneler var; kodun ve kayitlarin silinmez.
  choice /c EH /m "Silinsin mi? E=Evet, H=Hayir"
  if errorlevel 2 (
    echo Silinmedi.
  ) else (
    rmdir /s /q ".venv"
    echo Silindi.
  )
)
if exist ".kurulum_tamam" del /q ".kurulum_tamam"
echo.
echo Kurulum bitti. Masaustundeki "Borsa ve Fon Analiz" simgesine cift tikla.
pause
