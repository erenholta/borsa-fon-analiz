@echo off
chcp 65001 >nul
title Borsa ^& Fon Analiz
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" ( echo Once baslat.bat ile kurulumu yapin. & pause & exit /b )
echo DIKKAT: Uygulama ayni Wi-Fi'deki cihazlara acilir. Sadece ev/is yerinin guvendigin agda kullan.
echo Telefonda: http://BILGISAYAR-IP:8501   (IP icin: ipconfig -^> IPv4 Address)
".venv\Scripts\python.exe" -m streamlit run app.py --logger.level=error --server.address 0.0.0.0
pause
