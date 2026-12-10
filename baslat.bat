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
"%PY%" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --server.enableXsrfProtection true --server.enableWebsocketCompression true --server.runOnSave false --browser.gatherUsageStats false --client.toolbarMode minimal --logger.level error
pause
