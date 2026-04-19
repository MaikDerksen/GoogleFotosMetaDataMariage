import os
import json
import time
import sys
import stat
import ctypes

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

def set_file_times(filepath, timestamp):
    """
    Sets the modification and Windows creation time of the file to the given timestamp.
    """
    # Remove read-only attribute if present
    try:
        os.chmod(filepath, stat.S_IWRITE)
    except Exception:
        pass

    # Update modification and access times
    try:
        os.utime(filepath, (timestamp, timestamp))
    except Exception as e:
        print(f"  Warning: Could not set utime for {filepath} - {e}")

    # Update creation time on Windows
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        
        timestamp_ms = int(timestamp * 1000)
        # Windows file time is measured in 100-nanosecond intervals since Jan 1, 1601
        filetime = int((timestamp_ms * 10000) + 116444736000000000)
        
        GENERIC_WRITE = 1073741824 # 0x40000000
        FILE_SHARE_READ = 1
        FILE_SHARE_WRITE = 2
        OPEN_EXISTING = 3
        FILE_ATTRIBUTE_NORMAL = 128
        
        # open file handle
        handle = ctypes.windll.kernel32.CreateFileW(
            filepath,
            GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None,
            OPEN_EXISTING,
            FILE_ATTRIBUTE_NORMAL,
            None
        )
        
        if handle != -1:
            creation_time = wintypes.FILETIME()
            creation_time.dwLowDateTime = filetime & 0xFFFFFFFF
            creation_time.dwHighDateTime = filetime >> 32
            
            ctypes.windll.kernel32.SetFileTime(handle, ctypes.byref(creation_time), None, None)
            ctypes.windll.kernel32.CloseHandle(handle)
        else:
             print(f"  Warning: Could not open handle to set creation time for {filepath}")

def update_exif_jpeg(filepath, timestamp):
    """
    Attempts to update the internal EXIF data of JPEGs using the piexif library.
    """
    try:
        import piexif
        from datetime import datetime
    except ImportError:
        return False
        
    try:
        if not filepath.lower().endswith(('.jpg', '.jpeg')):
            return False
            
        exif_dict = piexif.load(filepath)
        dt_str = datetime.fromtimestamp(timestamp).strftime("%Y:%m:%d %H:%M:%S")
        
        # Ensure IFDs exist
        if '0th' not in exif_dict: exif_dict['0th'] = {}
        if 'Exif' not in exif_dict: exif_dict['Exif'] = {}
            
        exif_dict['0th'][piexif.ImageIFD.DateTime] = dt_str.encode('utf-8')
        exif_dict['Exif'][piexif.ExifIFD.DateTimeOriginal] = dt_str.encode('utf-8')
        exif_dict['Exif'][piexif.ExifIFD.DateTimeDigitized] = dt_str.encode('utf-8')
        
        exif_bytes = piexif.dump(exif_dict)
        piexif.insert(exif_bytes, filepath)
        return True
    except Exception as e:
        print(f"  Warning: Could not update EXIF for {filepath}: {e}")
        return False

def find_json_files(directory):
    json_data = []
    for root, dirs, files in os.walk(directory):
        for f in files:
            if f.lower().endswith('.json'):
                path = os.path.join(root, f)
                try:
                    with open(path, 'r', encoding='utf-8') as f_in:
                        data = json.load(f_in)
                    
                    title = data.get('title', '')
                    timestamp = None
                    if 'photoTakenTime' in data and 'timestamp' in data['photoTakenTime']:
                        timestamp = int(data['photoTakenTime']['timestamp'])
                    
                    if timestamp:
                        json_data.append({
                            'path': path,
                            'dir': os.path.dirname(path),
                            'title': title,
                            'timestamp': timestamp,
                            'used': False
                        })
                except Exception as e:
                    pass
    return json_data

def process_directory(directory):
    print(f"Scanning for JSON files in '{directory}'...")
    json_data = find_json_files(directory)
    print(f"Found {len(json_data)} valid JSON files with timestamps.")
    
    media_files = []
    for root, dirs, files in os.walk(directory):
        for f in files:
            # exclude scripts and json files
            if not f.lower().endswith('.json') and not f.endswith('.py') and not f.endswith('.txt'):
                media_files.append(os.path.join(root, f))
                
    print(f"Found {len(media_files)} potential media files.")
    
    success_count = 0
    
    has_piexif = False
    try:
        import piexif
        has_piexif = True
        print("\n'piexif' library found! Will update EXIF data for JPEGs alongside formatting file dates.")
    except ImportError:
        print("\nNote: 'piexif' library not found. Will only update file system creation/modification times.")
        print("This is usually enough for Windows to correctly sort by date, but if you want EXIF in your images:")
        print("Run 'pip install piexif' in your terminal and rerun this script.\n")
        
    for media_path in media_files:
        filename = os.path.basename(media_path)
        media_dir = os.path.dirname(media_path)
        img_base, img_ext = os.path.splitext(filename)
        
        matched_json = None
        
        # 1. Exact match by title
        for j in json_data:
            if not j['used'] and j['dir'] == media_dir and j['title'] == filename:
                matched_json = j
                break
                
        # 2. Exact match by classic patterns (filename.ext.json or filename.json)
        if not matched_json:
            for j in json_data:
                if not j['used'] and j['dir'] == media_dir:
                    j_filename = os.path.basename(j['path'])
                    if j_filename == filename + ".json" or j_filename == img_base + ".json":
                        matched_json = j
                        break
                        
        # 3. Truncation match: if image filename was truncated but json retained full original title
        if not matched_json:
            for j in json_data:
                if not j['used'] and j['dir'] == media_dir and j['title']:
                    title_base, title_ext = os.path.splitext(j['title'])
                    # If image basename is a prefix of the title and they share the extension
                    if title_base.startswith(img_base) and img_ext.lower() == title_ext.lower():
                        matched_json = j
                        break
        
        # 4. Same prefix JSON filename (if both were truncated)
        if not matched_json:
             for j in json_data:
                if not j['used'] and j['dir'] == media_dir:
                    j_filename = os.path.basename(j['path'])
                    j_base = j_filename[:-5] # remove .json
                    
                    # If they share a long prefix and one is a prefix of the other plugin
                    common_len = 0
                    for c1, c2 in zip(img_base, j_base):
                        if c1 == c2: 
                            common_len += 1
                        else: 
                            break
                    if common_len >= 35 and (common_len == len(img_base) or common_len == len(j_base)):
                        matched_json = j
                        break

                        
        if matched_json:
            print(f"Mapped: {filename}  ->  {os.path.basename(matched_json['path'])}")
            
            timestamp = matched_json['timestamp']
            
            # Update File System times (Created / Modified / Accessed)
            set_file_times(media_path, timestamp)
            
            # Update internal JPEG EXIF if supported
            if has_piexif:
                update_exif_jpeg(media_path, timestamp)
                
            # Mark as used and delete JSON
            matched_json['used'] = True
            try:
                os.chmod(matched_json['path'], stat.S_IWRITE)
                os.remove(matched_json['path'])
                success_count += 1
            except Exception as e:
                print(f"  Failed to delete JSON {matched_json['path']}: {e}")
                
    print(f"\nDone! Successfully mapped metadata and deleted {success_count} JSON files.")

if __name__ == '__main__':
    # Fix unicode printing to console on Windows
    sys.stdout.reconfigure(encoding='utf-8')
    
    if not is_admin():
        print("Administrative privileges are required to modify these files.")
        print("Please click 'Yes' on the User Account Control (UAC) prompt!")
        
        script_path = os.path.abspath(sys.argv[0])
        args = [script_path] + sys.argv[1:]
        params = ' '.join([f'"{a}"' for a in args])
        
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, os.getcwd(), 1)
        sys.exit()
        
    # Default to the directory where the script is run
    directory = os.getcwd()
    if len(sys.argv) > 1:
        directory = sys.argv[1]
        
    process_directory(directory)
    
    # Keep the console window open when done
    input("\nProcessing finished! Press Enter to close this window...")
