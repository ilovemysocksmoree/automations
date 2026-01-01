import os
import hashlib
import csv
from pathlib import Path

# Get the current directory and the script file
script_path = Path(__file__).resolve()
current_dir = script_path.parent

# Prepare list to hold file data
file_data = []

# Loop through all files in the directory
for file in current_dir.iterdir():
    if file.is_file() and file != script_path:
        # Calculate SHA-256 hash
        hasher = hashlib.sha256()
        with open(file, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hasher.update(chunk)
        hash_val = hasher.hexdigest()
        
        # Get file size
        file_size = file.stat().st_size

        # Store result
        file_data.append((file.name, hash_val, file_size))

# Write results to CSV
csv_path = current_dir / "file_hashes.csv"
with open(csv_path, mode='w', newline='', encoding='utf-8') as csvfile:
    writer = csv.writer(csvfile)
    writer.writerow(["File Name", "SHA-256 Hash", "File Size (bytes)"])
    writer.writerows(file_data)

print(f"CSV created: {csv_path.name}")
