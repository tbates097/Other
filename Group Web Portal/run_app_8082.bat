@echo OFF
ECHO Starting Department Web Portal on PORT 8082...

REM Activate the correct Conda environment
CALL C:\ProgramData\miniconda3\Scripts\activate.bat dept_web_dash_env
IF %ERRORLEVEL% NEQ 0 (
    ECHO Failed to activate Conda environment: dept_web_dash_env
    EXIT /B 1
)
ECHO Conda environment 'dept_web_dash_env' activated for port 8082.

REM Explicitly set PYTHONPATH to prioritize this project's directory
SET "PYTHONPATH=c:\Users\TBates\Department Web Portal;%PYTHONPATH%"
ECHO PYTHONPATH set to: %PYTHONPATH%

ECHO Starting Waitress on port 8082...
REM Ensure 'server:app' matches your Flask file (server/app.py) and instance name ('app')
waitress-serve --host 127.0.0.1 --port 8082 server.app:app

ECHO Waitress process (8082) for Department Web Portal finished.