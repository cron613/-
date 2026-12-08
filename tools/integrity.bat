@echo off
rem MIA integrity: integrity.bat make "folder"  /  integrity.bat check "folder"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0mia_integrity.ps1" %*
pause
