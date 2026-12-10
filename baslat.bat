@echo off
chcp 65001 >nul
title Borsa ^& Fon Analiz
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python bulunamadi. https://www.python.org/downloads/ adresinden Python 3.11+ kurun.
  echo Kurulumda "Add python.exe to PATH" kutusunu isaretleyin.
  pause & exit /b
)
if not exist ".venv\Scripts\python.exe" (
  echo Ilk calistirma: bu klasore ozel, izole bir Python ortami kuruluyor...
  python -m venv .venv || (pause & exit /b)
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
)
fc /b requirements.txt ".venv\kurulu.txt" >nul 2>nul
if errorlevel 1 (
  echo Kutuphaneler kuruluyor / guncelleniyor...
  ".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt || (pause & exit /b)
  copy /y requirements.txt ".venv\kurulu.txt" >nul
)
echo Uygulama sadece bu bilgisayarda aciliyor: http://localhost:8501
".venv\Scripts\python.exe" -m streamlit run app.py --logger.level=error
pause
