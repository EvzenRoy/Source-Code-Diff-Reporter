@echo off
REM Ada Diff Comparator - Windows Launcher
REM Double-click this file to run the application

python ada_diff_gui.py
if errorlevel 1 (
    echo.
    echo Error: Python is not installed or not in PATH.
    echo Please install Python 3.8 or later from https://www.python.org/
    echo.
    pause
)
