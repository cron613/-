@echo off
rem MIA memo: build all 7 executables. Option: -Go "path\to\go.exe"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0mia_memo_build.ps1" %*
pause
