@echo off
REM =================================================================
REM  This script first deletes a scheduled task named "CameraImport"
REM  and then deletes the "CameraImport.bat" file from the user's
REM  Startup folder.
REM =================================================================

REM --- Section 1: Delete the Scheduled Task ---

set "taskName=CameraImport"
echo.
echo --- Checking for Scheduled Task: "%taskName%" ---
echo.

REM Use schtasks /query to check if the task exists.
REM The `>nul 2>&1` part suppresses the output (both standard and error).
schtasks /query /tn "%taskName%" >nul 2>&1

REM Check the errorlevel. If it's 0, the task was found.
if %errorlevel% equ 0 (
    echo Task "%taskName%" found. Attempting to delete...
    REM Use schtasks /delete to remove the task. /f forces the deletion.
    schtasks /delete /tn "%taskName%" /f
    echo.
    echo Task deleted.
) else (
    echo Task "%taskName%" not found. No action needed.
)

REM =================================================================

REM --- Section 2: Delete the Startup File ---

set "targetFile=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\CameraImport.bat"
echo.
echo --- Checking for Startup File ---
echo %targetFile%
echo.

REM --- Check if the file exists ---
if exist "%targetFile%" (
    REM --- If the file is found, delete it ---
    echo File found. Deleting...
    del "%targetFile%"

    REM --- Verify the file was deleted ---
    if not exist "%targetFile%" (
        echo File successfully deleted.
    ) else (
        echo ERROR: Could not delete the file. It might be in use or you may not have permission.
    )
) else (
    REM --- If the file does not exist, inform the user ---
    echo File not found. No action needed.
)

echo.
echo =================================================================
echo Script finished.
echo.

REM --- Pause the script so the user can read the output ---
pause
