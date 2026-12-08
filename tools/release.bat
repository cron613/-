@echo off
rem MIA release build. Set MIA_RENPY to renpy.exe path, or pass -RenPy "path".
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0mia_release.ps1" %*
pause
