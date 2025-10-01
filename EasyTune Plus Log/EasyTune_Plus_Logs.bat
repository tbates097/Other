@echo off
REM Production service script for EasyTune Plus Log
echo Starting EasyTune Plus Log Service...

REM Navigate to application directory
cd /d "C:\Users\TBates\EasyTune Plus Analysis"

REM Activate conda environment
call conda activate dept_web_dash_env

REM Set production environment
set FLASK_ENV=production

REM Start the application
python app.py