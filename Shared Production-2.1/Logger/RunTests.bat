@echo off
setlocal EnableExtensions

rem Change to the directory of this script
cd /d "%~dp0"

rem Prefer Python launcher 'py', else fall back to 'python'
where py >nul 2>nul
if %ERRORLEVEL%==0 (
  set "LAUNCH=py"
) else (
  set "LAUNCH=python"
)

rem Prevent writing .pyc and __pycache__
set "PYTHONDONTWRITEBYTECODE=1"

rem Optional flag to enable GUI tests: --gui
set "ENABLE_GUI=0"
if "%~1"=="--gui" (
  set "ENABLE_GUI=1"
  shift
)

rem Any remaining args are passed to unittest (e.g., test_Logger.TestTextLogger)
if "%~1"=="" (
  set "TESTARGS="
) else (
  set "TESTARGS=%*"
)

if "%ENABLE_GUI%"=="1" (
  echo Enabling GUI tests for this run
  set "RUN_GUI_TESTS=1"
)

echo Running unit tests using %LAUNCH% %TESTARGS%
%LAUNCH% -m unittest -v %TESTARGS%
set "EXITCODE=%ERRORLEVEL%"

pause
endlocal & exit /b %EXITCODE%


