@echo off
setlocal
pushd "%~dp0.."
if errorlevel 1 exit /b 1
if not "%~1"=="" goto select
echo [1] All game acceptance tests
echo [2] Virtual mouse: title screen to ending
echo [3] Extreme cases: audio, logging, and letter repair
echo [4] Glitch storm: damaged saves, audio failure, and bad time values
choice /c 1234 /n /m "Select [1-4]: "
if errorlevel 255 goto invalid
if errorlevel 4 goto chaos
if errorlevel 3 goto extreme
if errorlevel 2 goto mouse
if errorlevel 1 goto all
goto invalid

:select
if /i "%~1"=="all" goto all
if /i "%~1"=="mouse" goto mouse
if /i "%~1"=="extreme" goto extreme
if /i "%~1"=="chaos" goto chaos
goto invalid

:all
set "MIA_TEST_PATTERN=."
goto run

:mouse
set "MIA_TEST_PATTERN=^TestJourneyFromStartToLetter$"
goto run

:extreme
set "MIA_TEST_PATTERN=^Test(AudioAndErrorStorageFailTogether|RepairRefusesWrongWordWithoutChangingDamagedLetter|LockedLetterSurvivesGameSaveFailure)$"
goto run

:chaos
set "MIA_TEST_PATTERN=^TestGlitchStormContinuesThroughTimedChoice$"

:run
if not exist test-results mkdir test-results
set "MIA_TEST_LOG=test-results\mia-test-%RANDOM%-%RANDOM%.log"
echo Running acceptance tests. Log: "%MIA_TEST_LOG%"
go -C tests/acceptance test -v -count=1 -timeout 15m -run "%MIA_TEST_PATTERN%" > "%MIA_TEST_LOG%" 2>&1
set "MIA_TEST_EXIT=%ERRORLEVEL%"
type "%MIA_TEST_LOG%"
echo Log: "%MIA_TEST_LOG%"
if "%~1"=="" pause
popd
exit /b %MIA_TEST_EXIT%

:invalid
echo Usage: mia-test.bat [all^|mouse^|extreme^|chaos]
popd
exit /b 2
