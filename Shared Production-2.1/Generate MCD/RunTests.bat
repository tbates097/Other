@echo off
rem Prevent writing .pyc and __pycache__
set "PYTHONDONTWRITEBYTECODE=1"

echo ========================================
echo GenerateMCD Unit Test Runner
echo ========================================
echo.

if "%1"=="" (
    echo Running all tests with default verbosity...
    python run_tests.py
) else if "%1"=="-v" (
    echo Running all tests with verbose output...
    python run_tests.py --verbosity 2
) else if "%1"=="-q" (
    echo Running all tests with quiet output...
    python run_tests.py --verbosity 0
) else if "%1"=="-l" (
    echo Listing all available tests...
    python run_tests.py --list
) else if "%1"=="-h" (
    echo Usage:
    echo   RunTests.bat          - Run all tests with default verbosity
    echo   RunTests.bat -v       - Run all tests with verbose output
    echo   RunTests.bat -q       - Run all tests with quiet output
    echo   RunTests.bat -l       - List all available tests
    echo   RunTests.bat -h       - Show this help message
    echo   RunTests.bat [test]   - Run a specific test class or method
    echo.
    echo Examples:
    echo   RunTests.bat TestAerotechController
    echo   RunTests.bat TestAerotechController.test_init_with_valid_paths
) else (
    echo Running specific test: %1
    python run_tests.py --test %1
)

echo.
echo ========================================
echo Test run completed.
echo ========================================

pause