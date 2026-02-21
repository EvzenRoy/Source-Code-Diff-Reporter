# Ada Diff Comparator - GUI Application

A simple graphical application to compare Ada source files between two folders and generate an HTML diff report with line-by-line developer remarks.

## 📋 Requirements

- Python 3.8 or later
- No additional libraries needed (uses built-in `tkinter`)

## 🚀 Quick Start

### Windows
1. **Double-click** `run_ada_diff.bat`
   - OR run from command line: `python ada_diff_gui.py`

### Linux/Mac
1. **Double-click** `run_ada_diff.sh` (may need to mark as executable first)
   - OR run from terminal: `./run_ada_diff.sh`
   - OR run directly: `python3 ada_diff_gui.py`

### Make executable on Linux/Mac (if needed)
```bash
chmod +x run_ada_diff.sh
chmod +x ada_diff_gui.py
```

## 📖 How to Use

1. **Launch the application** using one of the methods above
2. **Select Old Folder** - Click "Browse..." and choose the first version folder
3. **Select New Folder** - Click "Browse..." and choose the second version folder
4. **(Optional)** Check "Include unchanged files" if you want to see all files
5. **Click "Generate Diff Report"** - The app will compare the folders
6. **Open the HTML report** - Click "Yes" to open it in your browser

## ✨ Features

### GUI Application
- Simple point-and-click interface
- No command-line knowledge needed
- Progress indicator during comparison
- Automatic report generation
- Opens report in default browser

### HTML Report
- Side-by-side diff view
- Color-coded changes (green = added, red = deleted)
- Line numbers for both versions
- **Developer remarks** - Text input for each changed line
- **Auto-save** - Remarks saved automatically in browser
- **Export button** - Download all remarks as a text file

### Supported Files
- `.ada` - Ada source files
- `.adb` - Ada body files
- `.ads` - Ada specification files

## 📂 Files Included

- `ada_diff_gui.py` - Main GUI application (can be run directly)
- `run_ada_diff.bat` - Windows launcher (double-click)
- `run_ada_diff.sh` - Linux/Mac launcher (double-click)
- `ada_diff_report.py` - Command-line version (optional)

## 💡 Command-Line Usage (Optional)

If you prefer command-line:

```bash
python ada_diff_report.py /path/to/old_folder /path/to/new_folder

# With custom output file
python ada_diff_report.py /path/to/old /path/to/new --output my_report.html

# Include unchanged files
python ada_diff_report.py /path/to/old /path/to/new --include-unchanged
```

## 🔧 Troubleshooting

### "Python is not installed" error
- Install Python from https://python.org/downloads
- Make sure to check "Add Python to PATH" during installation

### GUI doesn't open on Linux/Mac
- Install tkinter: `sudo apt-get install python3-tk` (Ubuntu/Debian)
- Or: `brew install python-tk` (Mac with Homebrew)

### Double-click doesn't work
- Run from terminal/command prompt instead
- Check file permissions on Linux/Mac: `chmod +x run_ada_diff.sh`

## 📄 Report Features

The generated HTML report includes:

1. **Header** - Comparison summary and folder paths
2. **File sections** - One section per file with:
   - File status (MODIFIED, ADDED, REMOVED)
   - Line change counts (+X, -Y)
   - Side-by-side diff table
3. **Developer remarks column** - Input field for each changed line
4. **Auto-save** - Remarks persist in browser localStorage
5. **Export button** - Download remarks as `.txt` file

## 🎯 Workflow

1. Run the GUI application
2. Select two folder versions to compare
3. Generate the HTML report
4. Open report in browser
5. Add remarks for each changed line
6. Export remarks when done
7. Share report + remarks with team

## 📝 Notes

- The report is saved to your home directory with a timestamp
- Remarks are saved in your browser (per-report, using localStorage)
- Export creates a text file with all your remarks
- The HTML report is standalone - can be shared/emailed

## 🆘 Support

For issues or questions:
1. Check that Python 3.8+ is installed: `python --version` or `python3 --version`
2. Verify tkinter is available: `python -m tkinter` (should open a test window)
3. Run from command line to see error messages

---

**Version:** 1.0  
**License:** MIT  
**Author:** Ada Diff Tool
