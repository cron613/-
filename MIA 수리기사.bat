@echo off
rem MIA repairman: checks and repairs a .mia letter. Drop a .mia file onto this file, or double-click
rem to check the letter in the game's save folder. It asks for the word only if the letter needs it.
rem ASCII only on purpose (a Korean name inside a .bat breaks on non-Korean Windows); MIA *.exe = the MIA memo program.
for %%F in ("%~dp0MIA *.exe") do (
    start "" "%%~fF" --repair %*
    goto :eof
)
echo MIA memo program (MIA *.exe) was not found next to this file.
pause
