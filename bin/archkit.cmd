@echo off
rem Keep %errorlevel% out of ( ) blocks: cmd expands it when the block is parsed,
rem so the exit code would always be 0. A bare "exit /b" passes the last one on.
where py >nul 2>&1
if not errorlevel 1 py -3 -B "%~dp0..\scripts\archkit.py" %* & exit /b
python3 -B "%~dp0..\scripts\archkit.py" %*
if not errorlevel 9009 exit /b
python -B "%~dp0..\scripts\archkit.py" %*
