@echo off
chcp 65001 >nul
title Borsa ^& Fon Analiz (telefon erisimi)
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\BorsaFonAnaliz\venv\Scripts\python.exe"
if not exist "%PY%" ( echo Once kur.bat ile kurulumu yapin. & pause & exit /b )
echo DIKKAT: Uygulama ayni Wi-Fi'deki cihazlara acilir. Sadece guvendigin agda kullan.
for /f "usebackq delims=" %%k in (`""%PY%" -c "import secrets;print(secrets.token_hex(4).upper())""`) do set "BA_ERISIM_KODU=%%k"
if not defined BA_ERISIM_KODU set "BA_ERISIM_KODU=%RANDOM%%RANDOM%%RANDOM%"
echo Telefonda: http://BILGISAYAR-IP:8501   (IP icin: ipconfig -^> IPv4 Address)
echo.
echo   ERISIM KODU: %BA_ERISIM_KODU%   (her baslatmada degisir)
echo.
"%PY%" -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true --server.enableXsrfProtection true --server.enableWebsocketCompression true --server.runOnSave false --browser.gatherUsageStats false --client.toolbarMode minimal --logger.level error
pause
