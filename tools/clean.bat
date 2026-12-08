@echo off
rem MIA: reset to a fresh state (game records, caches). Options: -Go -Python -Release
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0mia_clean.ps1" %*
pause
