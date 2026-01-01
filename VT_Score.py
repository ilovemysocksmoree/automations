import os
import hashlib
import requests
import csv
import time
from datetime import datetime
from pathlib import Path

# VirusTotal API Configuration
VT_API_KEY = "09e30550f6658132879bfd5d9397306c7761b1a559759ae2834e54d7fee4e9ac"
VT_API_URL = "https://www.virustotal.com/api/v3/files/"

def calculate_file_hash(filepath):
    """Calculate SHA-256 hash of a file"""
    sha256_hash = hashlib.sha256()
    try:
        with open(filepath, "rb") as f:
            # Read file in chunks to handle large files
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    except Exception as e:
        print(f"Error calculating hash for {filepath}: {e}")
        return None

def get_vt_score(file_hash):
    """Query VirusTotal API for file hash and get detection score"""
    headers = {
        "x-apikey": VT_API_KEY
    }
    
    try:
        response = requests.get(f"{VT_API_URL}{file_hash}", headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            stats = data['data']['attributes']['last_analysis_stats']
            
            # Calculate VT score
            malicious = stats.get('malicious', 0)
            suspicious = stats.get('suspicious', 0)
            total_engines = sum(stats.values())
            
            # VT Score format: malicious/total
            vt_score = f"{malicious}/{total_engines}"
            detection_rate = f"{malicious + suspicious}/{total_engines}"
            
            return {
                'vt_score': vt_score,
                'malicious': malicious,
                'suspicious': suspicious,
                'total_engines': total_engines,
                'detection_rate': detection_rate,
                'found': True
            }
        elif response.status_code == 404:
            return {'vt_score': 'Not found in VT', 'found': False}
        else:
            return {'vt_score': f'Error: {response.status_code}', 'found': False}
            
    except Exception as e:
        print(f"Error querying VirusTotal: {e}")
        return {'vt_score': f'Error: {str(e)}', 'found': False}

def scan_folder(folder_path):
    """Scan all files in the specified folder"""
    results = []
    
    if not os.path.exists(folder_path):
        print(f"Error: Folder '{folder_path}' does not exist!")
        return results
    
    print(f"Scanning folder: {folder_path}")
    print("=" * 60)
    
    # Get all files in the folder (excluding subdirectories)
    files = [f for f in os.listdir(folder_path) 
             if os.path.isfile(os.path.join(folder_path, f))]
    
    if not files:
        print("No files found in the folder.")
        return results
    
    print(f"Found {len(files)} file(s) to scan.\n")
    
    for idx, filename in enumerate(files, 1):
        filepath = os.path.join(folder_path, filename)
        
        # Skip the script itself and CSV files
        if filename.endswith('.py') or filename.endswith('.csv'):
            print(f"[{idx}/{len(files)}] Skipping: {filename}")
            continue
        
        print(f"[{idx}/{len(files)}] Processing: {filename}")
        
        # Calculate file hash
        file_hash = calculate_file_hash(filepath)
        if not file_hash:
            results.append({
                'filename': filename,
                'file_hash': 'Error',
                'vt_score': 'Hash calculation failed',
                'malicious': 0,
                'suspicious': 0,
                'total_engines': 0,
                'detection_rate': 'N/A'
            })
            continue
        
        print(f"    SHA-256: {file_hash}")
        
        # Query VirusTotal
        vt_result = get_vt_score(file_hash)
        
        result_entry = {
            'filename': filename,
            'file_hash': file_hash,
            'vt_score': vt_result.get('vt_score', 'N/A'),
            'malicious': vt_result.get('malicious', 0),
            'suspicious': vt_result.get('suspicious', 0),
            'total_engines': vt_result.get('total_engines', 0),
            'detection_rate': vt_result.get('detection_rate', 'N/A')
        }
        
        results.append(result_entry)
        print(f"    VT Score: {result_entry['vt_score']}")
        print(f"    Detection Rate: {result_entry['detection_rate']}\n")
        
        # Rate limiting: VirusTotal free API allows 4 requests per minute
        time.sleep(16)  # Wait 16 seconds between requests
    
    return results

def save_to_csv(results, output_filename):
    """Save scan results to CSV file"""
    if not results:
        print("No results to save.")
        return
    
    try:
        with open(output_filename, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['filename', 'file_hash', 'vt_score', 'malicious', 
                         'suspicious', 'total_engines', 'detection_rate', 'scan_date']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for result in results:
                result['scan_date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                writer.writerow(result)
        
        print(f"\n✓ Results saved to: {output_filename}")
        print(f"✓ Total files scanned: {len(results)}")
        
        # Summary statistics
        malware_count = sum(1 for r in results if r.get('malicious', 0) > 0)
        print(f"✓ Files flagged as malicious: {malware_count}")
        
    except Exception as e:
        print(f"Error saving CSV: {e}")

def main():
    """Main function"""
    print("=" * 60)
    print("VirusTotal File Scanner")
    print("=" * 60)
    
    # Check if API key is set
    if VT_API_KEY == "YOUR_VIRUSTOTAL_API_KEY_HERE":
        print("\n⚠ WARNING: Please set your VirusTotal API key!")
        print("Get your free API key from: https://www.virustotal.com/gui/join-us")
        return
    
    # Get the current directory (where the script is located)
    current_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Scan the current directory
    results = scan_folder(current_dir)
    
    # Generate output CSV filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_csv = os.path.join(current_dir, f"vt_scan_results_{timestamp}.csv")
    
    # Save results to CSV
    save_to_csv(results, output_csv)
    
    print("\n" + "=" * 60)
    print("Scan completed!")
    print("=" * 60)

if __name__ == "__main__":
    main()