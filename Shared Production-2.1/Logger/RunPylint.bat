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

rem Ensure pylint is available
rem Ensure pylint is installed in the selected interpreter
%LAUNCH% -m pip show pylint >nul 2>nul
if errorlevel 1 (
  echo Installing pylint...
  %LAUNCH% -m pip install --user pylint
)

rem Files to lint: allow overriding via args, else default
if "%~1"=="" (
  set "FILES=Logger.py test_Logger.py"
) else (
  set "FILES=%*"
)

echo Running pylint using %LAUNCH% on: %FILES%
%LAUNCH% -m pylint --output-format=colorized --reports=n %FILES%
set "EXITCODE=%ERRORLEVEL%"

pause
endlocal & exit /b %EXITCODE%