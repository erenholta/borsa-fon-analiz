@echo off
chcp 65001 >nul
title Borsa ^& Fon Analiz (konsol)
cd /d "%~dp0"
rem Normal kullanim icin masaustundeki simgeyi kullan. Bu dosya hata ayiklama icindir (siyah pencerede calisir).
set "PY=%LOCALAPPDATA%\BorsaFonAnaliz\venv\Scripts\python.exe"
if not exist "%PY%" ( call "%~dp0kur.bat" )
fc /b requirements.txt "%LOCALAPPDATA%\BorsaFonAnaliz\kurulu.txt" >nul 2>nul
if errorlevel 1 ( call "%~dp0kur.bat" )
echo Uygulama sadece bu bilgisayarda aciliyor: http://localhost:8501
"%PY%" -m streamlit run app.py --logger.level=error
pause
