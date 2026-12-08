@echo off
rem MIA memo in a web browser - for computers where the memo window does not open.
rem You can also drop a .mia file onto this file.
rem ASCII only on purpose: a Korean file name written inside a .bat breaks on non-Korean Windows (code page),
rem so find the memo program next to this file by pattern instead (MIA *.exe = the MIA memo program).
for %%F in ("%~dp0MIA *.exe") do (
    start "" "%%~fF" --web %*
    goto :eof
)
echo MIA memo program (MIA *.exe) was not found next to this file.
pause
