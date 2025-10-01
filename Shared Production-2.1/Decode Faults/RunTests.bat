@echo off
rem Prevent writing .pyc and __pycache__
set "PYTHONDONTWRITEBYTECODE=1"

echo Running unit tests for DecodeFaults...
python -m unittest test_DecodeFaults.py -v

echo.
echo Unit tests complete.
pause
