@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\BorsaFonAnaliz\venv\Scripts\python.exe"
if not exist "%PY%" ( echo Once kur.bat ile kurulumu yapin. & pause & exit /b )
echo === 1/2 Kurulu kutuphanelerde bilinen guvenlik acigi taramasi (pip-audit, PyPA) ===
"%PY%" -m pip install --quiet pip-audit
"%PY%" -m pip_audit -r requirements.txt
"%PY%" -m pip cache purge >nul 2>nul
echo.
echo === 2/2 Windows Defender ile tarama ===
"%ProgramFiles%\Windows Defender\MpCmdRun.exe" -Scan -ScanType 3 -File "%~dp0"
"%ProgramFiles%\Windows Defender\MpCmdRun.exe" -Scan -ScanType 3 -File "%LOCALAPPDATA%\BorsaFonAnaliz"
echo.
echo Tarama bitti. "No known vulnerabilities" ve "found no threats" goruyorsan temiz.
pause
