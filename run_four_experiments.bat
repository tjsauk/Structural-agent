@echo off
setlocal
cd /d "%~dp0"
call setup_python.bat
if errorlevel 1 goto failed
%PYTHON_CMD% run_repeats.py %*
if errorlevel 1 goto failed
echo All four runs and analyses complete. Send only PAPER_RESULTS.zip from the batch folder.
pause
exit /b 0
:failed
echo Batch did not finish. Preserve its folder. Resume with run_four_experiments.bat --resume "path to batch".
pause
exit /b 1
