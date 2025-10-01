@echo off
rem Prevent writing .pyc and __pycache__
set "PYTHONDONTWRITEBYTECODE=1"

echo Running pylint on DecodeFaults.py...
pylint DecodeFaults.py

echo.
echo Pylint analysis complete.
pause
