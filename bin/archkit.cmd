@echo off
where py >nul 2>&1
if %errorlevel%==0 (
  py -3 -B "%~dp0..\scripts\archkit.py" %*
  exit /b %errorlevel%
)
python3 -B "%~dp0..\scripts\archkit.py" %*
if %errorlevel%==9009 (
  python -B "%~dp0..\scripts\archkit.py" %*
)
