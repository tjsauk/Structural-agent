@echo off
setlocal
cd /d "%~dp0"
python -m pip install -r requirements-long-run-figure.txt
if errorlevel 1 goto failed
python analysis\plot_repeated_relations.py reference_results\long_run\RECOVERED_LIFT_20261202_063914.zip --output results\repeated_relations
if errorlevel 1 goto failed
echo Results: results\repeated_relations
pause
exit /b 0
:failed
echo Failed. See error above.
pause
exit /b 1
