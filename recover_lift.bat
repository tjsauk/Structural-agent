@echo off
setlocal
cd /d "%~dp0"
call setup_python.bat
if errorlevel 1 goto failed
%PYTHON_CMD% recover_lift.py %*
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Recovery did not finish. Original results have not been deleted.
pause
exit /b 1
