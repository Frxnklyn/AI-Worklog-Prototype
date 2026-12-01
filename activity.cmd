@echo off
setlocal
set PYTHONUTF8=1
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
    if not errorlevel 1 goto usepy
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if errorlevel 1 goto nopy
python "%~dp0scripts\worklog.py" activity %*
goto finished
:usepy
py -3 "%~dp0scripts\worklog.py" activity %*
goto finished
:nopy
echo Python 3.9 or newer required.
cmd /c exit 1
:finished
set "rc=%errorlevel%"
if not "%rc%"=="0" echo Operation failed with code %rc%.
exit /b %rc%
