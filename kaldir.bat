@echo off
chcp 65001 >nul
title Borsa ^& Fon Analiz - Kaldir
cd /d "%~dp0"
set "HEDEF=%LOCALAPPDATA%\BorsaFonAnaliz"
echo Silinecekler:
echo   - Masaustu ve Baslat menusundeki "Borsa ve Fon Analiz" kisayollari
echo   - %HEDEF%  ^(kutuphaneler ve uygulama penceresi ayarlari^)
echo Silinmeyecekler: bu klasordeki kod, portfoyun, alarmlarin ^(kayitlar klasoru^).
choice /c EH /m "Devam edilsin mi? E=Evet, H=Hayir"
if errorlevel 2 exit /b
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0kisayol.ps1" -Sil
if exist "%HEDEF%" rmdir /s /q "%HEDEF%"
echo Kaldirildi.
pause
