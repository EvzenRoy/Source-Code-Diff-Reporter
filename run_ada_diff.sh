#!/bin/bash
# Ada Diff Comparator - Linux/Mac Launcher
# Double-click this file (or run: ./run_ada_diff.sh) to launch the application

# Make sure we're in the script's directory
cd "$(dirname "$0")"

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed."
    echo "Please install Python 3.8 or later."
    exit 1
fi

# Run the GUI application
python3 ada_diff_gui.py
