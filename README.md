# Google Photos Metadata Fixer (Windows)

When exporting photos from Google Photos via Google Takeout, the overall metadata (such as the date the photo was taken) is often stripped from the image files and saved separately in `.json` files. This script restores that data by reading the JSON files, updating the file creation/modification timestamps on Windows, and optionally restoring EXIF data into JPEG images. After successfully applying the metadata, the script cleans up the directory by deleting the corresponding JSON files.

## Features

- **File System Timestamps**: Updates the Windows creation, modification, and access time so your file explorer sorts photos correctly by date.
- **EXIF Integration (Optional)**: Automatically writes EXIF `DateTimeOriginal` data back into `.jpg`/`.jpeg` files if the `piexif` library is installed.
- **Smart Mapping**: Maps JSON files to media via:
  - Exact file title matches
  - Regular patterns (e.g., `image.jpg.json` or `image.json`)
  - Long file name truncation handling
- **Auto Cleanup**: Deletes the JSON file automatically after successfully updating its corresponding media file out.
- **UAC Ready**: Automatically requests Windows UAC Administrator privileges which are required to change creation timestamps natively on Windows.

## Prerequisites

- **OS**: Windows (uses specific `ctypes.windll` operations for file attributes and UAC prompts).
- **Python**: Python 3.x installed on your system.

### Optional (but Recommended)
For internal EXIF data restoration in JPEGs, install the `piexif` package:
```bash
pip install -r requirements.txt
```
*(If `piexif` is not installed, the tool will still update the file system's creation and modification dates.)*

## Usage

1. Extract your Google Takeout export into a folder.
2. Place `fix_metadata.py` inside the extracted folder or pass the folder path as an argument.
3. Run the script:

**Double-click method:**
Simply double-click the `fix_metadata.py` file in Windows Explorer. It will prompt for Admin privileges and process the folder it resides in.

**Command Line Method:**
```bash
python fix_metadata.py "C:\path\to\your\Takeout\Google Fotos"
```

The console window will stay open after execution so you can review the summary of how many files were mapped and successfully fixed!

## License
[MIT License](LICENSE)
