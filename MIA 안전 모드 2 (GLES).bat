@echo off
rem MIA safe mode: use the gles2 renderer (for old or unusual graphics cards).
set RENPY_RENDERER=gles2
start "" "%~dp0MIA.exe" %*
