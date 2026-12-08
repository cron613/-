@echo off
rem MIA safe mode: use the angle2 renderer (for old or unusual graphics cards).
set RENPY_RENDERER=angle2
start "" "%~dp0MIA.exe" %*
