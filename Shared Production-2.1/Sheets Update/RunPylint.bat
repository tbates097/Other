@echo off
REM Run pylint on Python files and write reports

setlocal

REM Prevent __pycache__ folders from being created
set PYTHONDONTWRITEBYTECODE=1

REM Delete old reports if they exist
IF EXIST "pylintOutput.txt" (del "pylintOutput.txt")
IF EXIST "pylintTestOutput.txt" (del "pylintTestOutput.txt")

REM Run pylint on main program file
echo Running pylint on sheets_update.py...
pylint sheets_update.py >> "pylintOutput.txt"

REM Run pylint on test file
echo Running pylint on test_sheets_update.py...
pylint test_sheets_update.py >> "pylintTestOutput.txt"

echo.
echo Pylint reports generated:
echo - pylintOutput.txt (main program)
echo - pylintTestOutput.txt (test file)
echo.

pause