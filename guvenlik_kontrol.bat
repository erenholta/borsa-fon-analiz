@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === 1/2 Kurulu kutuphanelerde bilinen guvenlik acigi taramasi (pip-audit, PyPA) ===
if not exist ".venv\Scripts\python.exe" ( echo Once baslat.bat ile kurulumu yapin. & pause & exit /b )
".venv\Scripts\python.exe" -m pip install --quiet pip-audit
".venv\Scripts\python.exe" -m pip_audit -r requirements.txt
echo.
echo === 2/2 Windows Defender ile klasor taramasi ===
"%ProgramFiles%\Windows Defender\MpCmdRun.exe" -Scan -ScanType 3 -File "%~dp0"
echo.
echo Tarama bitti. "No known vulnerabilities" ve "found no threats" goruyorsan temiz.
pause
