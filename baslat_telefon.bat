@echo off
chcp 65001 >nul
title Borsa ^& Fon Analiz (telefon erisimi)
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\BorsaFonAnaliz\venv\Scripts\python.exe"
if not exist "%PY%" ( echo Once kur.bat ile kurulumu yapin. & pause & exit /b )
echo DIKKAT: Uygulama ayni Wi-Fi'deki cihazlara acilir. Sadece guvendigin agda kullan.
echo Telefonda: http://BILGISAYAR-IP:8501   (IP icin: ipconfig -^> IPv4 Address)
"%PY%" -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true --server.enableXsrfProtection true --server.enableWebsocketCompression true --server.runOnSave false --browser.gatherUsageStats false --client.toolbarMode minimal --logger.level error
pause
