@echo off
REM Run Python unit tests in this folder

setlocal

REM Prevent __pycache__ folders from being created
set PYTHONDONTWRITEBYTECODE=1

REM Prefer py launcher if available, fallback to python
where py >nul 2>nul
if %ERRORLEVEL%==0 (
    set PY=py -3
) else (
    set PY=python
)

%PY% -m unittest discover -s . -p "test_*.py"

set EXITCODE=%ERRORLEVEL%
echo.
if %EXITCODE%==0 (
    echo All tests passed.
) else (
    echo Tests failed with exit code %EXITCODE%.
)

pause


