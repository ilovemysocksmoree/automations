#!/usr/bin/env python3
"""
Malware Sample Hash Manager
Calculates SHA256 hashes of files, removes duplicates, and renames files to their hash values.
"""

import os
import hashlib
import shutil
import csv
from pathlib import Path
from collections import defaultdict
from datetime import datetime

def calculate_sha256(filepath):
    """Calculate SHA256 hash of a file."""
    sha256_hash = hashlib.sha256()
    try:
        with open(filepath, "rb") as f:
            # Read file in chunks to handle large files
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    except Exception as e:
        print(f"Error hashing {filepath}: {e}")
        return None

def process_malware_samples(directory_path):
    """
    Process malware samples: hash, remove duplicates, and rename.
    
    Args:
        directory_path: Path to directory containing malware samples
    """
    directory = Path(directory_path)
    
    if not directory.exists():
        print(f"Error: Directory {directory_path} does not exist")
        return
    
    # Dictionary to track hashes and their files
    hash_to_files = defaultdict(list)
    
    # List to store mapping data for CSV
    mapping_data = []
    
    print("Scanning files and calculating hashes...")
    print("-" * 60)
    
    # Get all files (excluding this script and CSV files)
    script_name = Path(__file__).name if '__file__' in globals() else 'autom-vtscore.py'
    files = [f for f in directory.iterdir() 
             if f.is_file() 
             and f.suffix.lower() not in ['.py', '.csv']
             and f.name != script_name]
    
    if not files:
        print("No files found to process")
        return
    
    # Calculate hashes for all files
    for filepath in files:
        print(f"Processing: {filepath.name}")
        file_hash = calculate_sha256(filepath)
        
        if file_hash:
            hash_to_files[file_hash].append(filepath)
            print(f"  Hash: {file_hash}")
    
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Total files processed: {len(files)}")
    print(f"Unique hashes found: {len(hash_to_files)}")
    
    # Find and remove duplicates
    duplicates_removed = 0
    files_renamed = 0
    
    for file_hash, file_list in hash_to_files.items():
        original_name = file_list[0].name
        extension = file_list[0].suffix
        
        if len(file_list) > 1:
            print(f"\nDuplicate files found for hash {file_hash}:")
            # Keep the first file, remove the rest
            for i, filepath in enumerate(file_list):
                if i == 0:
                    print(f"  [KEEP] {filepath.name}")
                else:
                    print(f"  [REMOVE] {filepath.name}")
                    try:
                        filepath.unlink()
                        duplicates_removed += 1
                    except Exception as e:
                        print(f"    Error removing: {e}")
            
            # Update the list to only contain the kept file
            file_list = [file_list[0]]
        
        # Rename the file to its hash
        original_file = file_list[0]
        new_name = f"{file_hash}{extension}"
        new_path = original_file.parent / new_name
        
        # Add to mapping data
        mapping_data.append({
            'original_name': original_name,
            'sha256_hash': file_hash,
            'new_name': new_name,
            'file_size': original_file.stat().st_size,
            'extension': extension
        })
        
        # Only rename if the name is different
        if original_file.name != new_name:
            try:
                original_file.rename(new_path)
                print(f"\nRenamed: {original_file.name} -> {new_name}")
                files_renamed += 1
            except Exception as e:
                print(f"Error renaming {original_file.name}: {e}")
    
    # Create CSV file with mapping
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_filename = directory / f"MALWARE_HASH_{timestamp}.csv"
    
    try:
        with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['original_name', 'sha256_hash', 'new_name', 'file_size', 'extension']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for row in mapping_data:
                writer.writerow(row)
        
        print(f"\n✓ CSV mapping file created: {csv_filename.name}")
    except Exception as e:
        print(f"\nError creating CSV file: {e}")
    
    print("\n" + "=" * 60)
    print("FINAL REPORT")
    print("=" * 60)
    print(f"Duplicates removed: {duplicates_removed}")
    print(f"Files renamed: {files_renamed}")
    print(f"Unique samples remaining: {len(hash_to_files)}")
    print(f"Mapping saved to: {csv_filename.name}")
    print("\nProcessing complete!")

if __name__ == "__main__":
    # Run in the current directory where the script is located
    current_dir = os.path.dirname(os.path.abspath(__file__))
    
    # If script path is empty, use current working directory
    if not current_dir:
        current_dir = os.getcwd()
    
    print("Malware Sample Hash Manager")
    print("=" * 60)
    print(f"Working directory: {current_dir}")
    
    # List all files in directory
    all_files = [f for f in Path(current_dir).iterdir() if f.is_file()]
    print(f"Total files in directory: {len(all_files)}")
    
    # List files to be processed
    processable = [f for f in all_files if f.suffix.lower() not in ['.py', '.csv']]
    print(f"Files to process: {len(processable)}")
    
    if processable:
        print("\nFiles that will be processed:")
        for f in processable[:10]:  # Show first 10
            print(f"  - {f.name}")
        if len(processable) > 10:
            print(f"  ... and {len(processable) - 10} more")
    
    print("=" * 60)
    print("\nWARNING: This will rename and delete duplicate files!")
    print("Make sure you have backups of your samples.")
    
    try:
        response = input("\nDo you want to continue? (yes/no): ").strip().lower()
        
        if response == 'yes':
            process_malware_samples(current_dir)
        else:
            print("Operation cancelled.")
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")
    except Exception as e:
        print(f"\nError: {e}")
        input("\nPress Enter to exit...")