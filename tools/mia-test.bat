@echo off
setlocal
pushd "%~dp0.."
if errorlevel 1 exit /b 1
if not "%~1"=="" goto select
echo [1] All game acceptance tests
echo [2] Virtual mouse: title screen to ending
echo [3] Extreme cases: audio, logging, and letter repair
choice /c 123 /n /m "Select [1-3]: "
if errorlevel 255 goto invalid
if errorlevel 3 goto extreme
if errorlevel 2 goto mouse
if errorlevel 1 goto all
goto invalid

:select
if /i "%~1"=="all" goto all
if /i "%~1"=="mouse" goto mouse
if /i "%~1"=="extreme" goto extreme
goto invalid

:all
set "MIA_TEST_PATTERN=."
goto run

:mouse
set "MIA_TEST_PATTERN=^TestJourneyFromStartToLetter$"
goto run

:extreme
set "MIA_TEST_PATTERN=^Test(AudioAndErrorStorageFailTogether|RepairRefusesWrongWordWithoutChangingDamagedLetter)$"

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
echo Usage: mia-test.bat [all^|mouse^|extreme]
popd
exit /b 2
