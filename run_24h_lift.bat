@echo off
setlocal
cd /d "%~dp0"
call setup_python.bat
if errorlevel 1 goto failed
%PYTHON_CMD% long_lift.py %*
if errorlevel 1 goto failed
echo Complete. Send only LIFT_RESULTS.zip from the new results folder.
pause
exit /b 0
:failed
echo Run did not complete. Check status.json and any partial LIFT_RESULTS.zip.
pause
exit /b 1
