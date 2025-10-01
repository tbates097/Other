@echo off

set deployment_location="\\aerofile\Engineer\10. Released Software\Shared Python Programs\production-2.1\"
set local_git_repository="C:\Users\tbates\Python\shared-python-programs"
set repository_name=Shared Python Programs

echo This script will overwrite all files in %deployment_location%
pause

if not exist %deployment_location% mkdir %deployment_location%

For /f "tokens=2-4 delims=/ " %%a in ('date /t') do (set mydate=%%c-%%a-%%b)
For /f "tokens=1-2 delims=/:" %%a in ("%TIME%") do (set mytime=%%a-%%b)

echo %username% released an update for %repository_name% at %TIME% on %DATE% >> %deployment_location%"\ReleaseLog.txt"
echo.  >> %deployment_location%"\ReleaseLog.txt"

echo Latest Commit: >> %deployment_location%"\ReleaseLog.txt"

git log -1 >> %deployment_location%"\ReleaseLog.txt"
echo.  >> %deployment_location%"\ReleaseLog.txt"

echo Tag: >> %deployment_location%"\ReleaseLog.txt"
git tag --points-at HEAD >> %deployment_location%"\ReleaseLog.txt"
echo.  >> %deployment_location%"\ReleaseLog.txt"

echo --------------------------------------------------------------------------- >> %deployment_location%"\ReleaseLog.txt"
echo.  >> %deployment_location%"\ReleaseLog.txt"

attrib +H %deployment_location%"\ReleaseLog.txt"

echo f | xcopy /y "%local_git_repository:"=%""Sheets Update\sheets_update.py" "%deployment_location:"=%""sheets_update.py"
echo f | xcopy /y "%local_git_repository:"=%""Logger\Logger.py" "%deployment_location:"=%""Logger.py"
echo f | xcopy /y "%local_git_repository:"=%""Decode Faults\DecodeFaults.py" "%deployment_location:"=%""DecodeFaults.py"
echo f | xcopy /y "%local_git_repository:"=%""Generate MCD\GenerateMCD.py" "%deployment_location:"=%""GenerateMCD.py"

pause
