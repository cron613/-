@echo off
rem MIA memo: download the 7 executables from GitHub Releases (for computers without Go).
rem Which release and the SHA-256 of each file are kept in tools\memo_release.txt and tools\memo_sha256.txt.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0mia_memo_get.ps1" %*
pause
