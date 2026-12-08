@echo off
rem 창이 안 뜰 때: 브라우저로 MIA 메모장을 연다. .mia 파일을 이 파일 위에 끌어다 놓아도 된다.
start "" "%~dp0MIA 메모장.exe" --web %*
