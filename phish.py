import os
import requests
import json
import csv
from io import StringIO
from dotenv import load_dotenv
from github_uploader import upload_to_github
from datetime import datetime
import time

# Load .env variables
load_dotenv()

# API Keys (some services require them)
PHISHTANK_API_KEY = os.getenv("PHISHTANK_API_KEY")  # Optional but recommended
URLSCAN_API_KEY = os.getenv("URLSCAN_API_KEY")  # Optional

# Constants
PHISHING_URLS_FILE = "phishing_urls.txt"
PHISHING_DETAILS_FILE = "phishing_details.json"

# Headers
STANDARD_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
}


def load_existing_urls():
    """Load existing URLs from file to prevent duplicates"""
    if os.path.exists(PHISHING_URLS_FILE):
        with open(PHISHING_URLS_FILE, 'r') as f:
            return set(line.strip() for line in f if line.strip())
    return set()


def is_url_live(url, timeout=5):
    """Check if URL is live and accessible"""
    try:
        response = requests.head(url, timeout=timeout, allow_redirects=True, 
                                headers=STANDARD_HEADERS, verify=False)
        # Consider both successful responses and redirects as "live"
        return response.status_code < 500
    except requests.exceptions.SSLError:
        # SSL errors often mean the phishing site is still up but has cert issues
        try:
            response = requests.head(url, timeout=timeout, allow_redirects=True, 
                                    headers=STANDARD_HEADERS, verify=False)
            return True
        except:
            return False
    except Exception as e:
        # Try GET request as fallback (some sites block HEAD)
        try:
            response = requests.get(url, timeout=timeout, allow_redirects=True,
                                   headers=STANDARD_HEADERS, verify=False, stream=True)
            return response.status_code < 500
        except:
            return False


def fetch_urls_from_phishtank():
    """Fetch phishing URLs from PhishTank"""
    print("[*] Fetching URLs from PhishTank...")
    try:
        # PhishTank provides a JSON feed
        url = "http://data.phishtank.com/data/online-valid.json"
        
        response = requests.get(url, timeout=30, headers=STANDARD_HEADERS)
        response.raise_for_status()
        
        data = response.json()
        urls = [entry['url'] for entry in data if entry.get('url')]
        print(f"[+] PhishTank returned {len(urls)} URLs")
        return urls
    except Exception as e:
        print(f"[!] Error fetching from PhishTank: {e}")
        return []


def fetch_urls_from_openphish():
    """Fetch phishing URLs from OpenPhish"""
    print("[*] Fetching URLs from OpenPhish...")
    try:
        url = "https://openphish.com/feed.txt"
        response = requests.get(url, timeout=15, headers=STANDARD_HEADERS)
        response.raise_for_status()
        
        urls = [line.strip() for line in response.text.splitlines() if line.strip()]
        print(f"[+] OpenPhish returned {len(urls)} URLs")
        return urls
    except Exception as e:
        print(f"[!] Error fetching from OpenPhish: {e}")
        return []


def fetch_urls_from_urlhaus():
    """Fetch phishing URLs from URLhaus"""
    print("[*] Fetching phishing URLs from URLhaus...")
    try:
        url = "https://urlhaus.abuse.ch/downloads/csv_online/"
        response = requests.get(url, timeout=15, headers=STANDARD_HEADERS)
        response.raise_for_status()
        
        # Parse CSV
        lines = response.text.splitlines()
        urls = []
        
        for line in lines:
            if line.startswith('#') or not line.strip():
                continue
            try:
                # CSV format: id, dateadded, url, url_status, threat, tags, ...
                parts = line.split(',', 6)
                if len(parts) >= 3:
                    url_value = parts[2].strip('"')
                    # Filter for phishing-related tags
                    if len(parts) >= 6:
                        tags = parts[5].lower()
                        if 'phish' in tags or 'credential' in tags:
                            urls.append(url_value)
                    else:
                        urls.append(url_value)
            except:
                continue
        
        print(f"[+] URLhaus returned {len(urls)} phishing URLs")
        return urls
    except Exception as e:
        print(f"[!] Error fetching from URLhaus: {e}")
        return []


def fetch_urls_from_phishstats():
    """Fetch phishing URLs from PhishStats"""
    print("[*] Fetching URLs from PhishStats...")
    try:
        # PhishStats API endpoint
        url = "https://phishstats.info:2096/api/phishing?_sort=-date&_size=1000"
        response = requests.get(url, timeout=15, headers=STANDARD_HEADERS)
        response.raise_for_status()
        
        data = response.json()
        urls = [entry['url'] for entry in data if entry.get('url')]
        print(f"[+] PhishStats returned {len(urls)} URLs")
        return urls
    except Exception as e:
        print(f"[!] Error fetching from PhishStats: {e}")
        return []


def fetch_urls_from_certstream_phishing():
    """Fetch URLs from CertStream-Phishing (GitHub repo)"""
    print("[*] Fetching URLs from CertStream-Phishing...")
    try:
        # This is a community-maintained list
        url = "https://raw.githubusercontent.com/x0rz/phishing_catcher/master/suspicious_domains.txt"
        response = requests.get(url, timeout=15, headers=STANDARD_HEADERS)
        
        if response.status_code == 404:
            # Try alternative source
            url = "https://raw.githubusercontent.com/mitchellkrogza/Phishing.Database/master/phishing-urls-ACTIVE.txt"
            response = requests.get(url, timeout=15, headers=STANDARD_HEADERS)
        
        response.raise_for_status()
        domains = [line.strip() for line in response.text.splitlines() if line.strip()]
        # Convert domains to URLs
        urls = [f"http://{domain}" if not domain.startswith('http') else domain 
                for domain in domains]
        print(f"[+] CertStream-Phishing returned {len(urls)} URLs")
        return urls
    except Exception as e:
        print(f"[!] Error fetching from CertStream-Phishing: {e}")
        return []


def fetch_urls_from_phishing_database():
    """Fetch URLs from Phishing.Database (Mitchell Krogza)"""
    print("[*] Fetching URLs from Phishing.Database...")
    try:
        url = "https://raw.githubusercontent.com/mitchellkrogza/Phishing.Database/master/phishing-urls-ACTIVE-TODAY.txt"
        response = requests.get(url, timeout=15, headers=STANDARD_HEADERS)
        response.raise_for_status()
        
        urls = [line.strip() for line in response.text.splitlines() 
                if line.strip() and not line.startswith('#')]
        print(f"[+] Phishing.Database returned {len(urls)} URLs")
        return urls
    except Exception as e:
        print(f"[!] Error fetching from Phishing.Database: {e}")
        return []


def fetch_urls_from_threatfox_phishing():
    """Fetch phishing URLs from ThreatFox"""
    print("[*] Fetching phishing URLs from ThreatFox...")
    try:
        url = "https://threatfox.abuse.ch/api/v1/"
        payload = {"query": "fetch_recent"}
        headers = {'Content-Type': 'application/json'}
        
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json().get("data", [])
        
        # Filter for phishing-related IOCs
        urls = []
        for item in data:
            if item.get('ioc_type') == 'url':
                tags = str(item.get('tags', [])).lower()
                threat_type = str(item.get('threat_type', '')).lower()
                if 'phish' in tags or 'phish' in threat_type or 'credential' in tags:
                    urls.append(item['ioc'])
        
        print(f"[+] ThreatFox returned {len(urls)} phishing URLs")
        return urls
    except Exception as e:
        print(f"[!] Error fetching from ThreatFox: {e}")
        return []


def fetch_urls_from_urlscan():
    """Fetch phishing URLs from URLScan.io"""
    print("[*] Fetching URLs from URLScan.io...")
    try:
        # Search for phishing-tagged submissions
        url = "https://urlscan.io/api/v1/search/"
        params = {
            'q': 'tag:phishing',
            'size': 100
        }
        
        headers = STANDARD_HEADERS.copy()
        if URLSCAN_API_KEY:
            headers['API-Key'] = URLSCAN_API_KEY
        
        response = requests.get(url, params=params, headers=headers, timeout=15)
        response.raise_for_status()
        
        data = response.json()
        urls = []
        for result in data.get('results', []):
            page_url = result.get('page', {}).get('url')
            if page_url:
                urls.append(page_url)
        
        print(f"[+] URLScan.io returned {len(urls)} URLs")
        return urls
    except Exception as e:
        print(f"[!] Error fetching from URLScan.io: {e}")
        return []


def get_active_phishing_urls(target_count, check_live=True, fast_mode=False):
    """
    Collect unique, active phishing URLs from multiple sources
    
    Args:
        target_count: Number of NEW URLs to collect
        check_live: Whether to verify URLs are live
        fast_mode: Skip slower sources for faster collection
    """
    # Load existing URLs to avoid duplicates
    existing_urls = load_existing_urls()
    print(f"[*] Found {len(existing_urls)} existing URLs in file")
    
    collected = []
    all_candidates = set()
    
    print(f"[*] Collecting {target_count} new phishing URLs...")
    
    # Define sources - order by reliability and speed
    sources = [
        fetch_urls_from_openphish,           # Fast, reliable
        fetch_urls_from_phishing_database,   # Fast, active today
        fetch_urls_from_phishstats,          # Medium speed
        fetch_urls_from_urlhaus,             # Medium speed
        fetch_urls_from_threatfox_phishing,  # Fast
        fetch_urls_from_phishtank,           # Slower, large dataset
    ]
    
    if not fast_mode:
        sources.extend([
            fetch_urls_from_urlscan,         # Requires API key, medium speed
            fetch_urls_from_certstream_phishing,  # Can be slow
        ])
    
    # Fetch from all sources
    print("[*] Fetching URLs from all sources...")
    for source in sources:
        try:
            urls = source()
            for url in urls:
                if url and url.startswith('http'):
                    all_candidates.add(url)
            time.sleep(0.5)  # Small delay between sources
        except Exception as e:
            print(f"[!] Error with source {source.__name__}: {e}")
            continue
    
    print(f"[*] Found {len(all_candidates)} total candidate URLs from sources")
    
    # Filter out existing URLs
    new_candidates = list(all_candidates - existing_urls)
    print(f"[*] {len(new_candidates)} are new (not in existing file)")
    
    if not new_candidates:
        print("[!] No new URLs found. All URLs already exist in file.")
        return []
    
    # Check which ones are live
    checked_count = 0
    for url in new_candidates:
        if len(collected) >= target_count:
            break
        
        checked_count += 1
        
        if check_live:
            print(f"[*] Checking ({checked_count}/{len(new_candidates)}): {url[:60]}...")
            if is_url_live(url):
                print(f"[+] Live ({len(collected)+1}/{target_count}): {url}")
                collected.append(url)
            else:
                print(f"[-] Dead: {url[:60]}...")
            
            # Small delay to avoid rate limiting
            if checked_count % 10 == 0:
                time.sleep(1)
        else:
            # Skip live check for faster collection
            print(f"[+] Added ({len(collected)+1}/{target_count}): {url}")
            collected.append(url)
    
    if not collected:
        print("[!] No new live phishing URLs found.")
    else:
        print(f"[+] Collected {len(collected)} new verified phishing URLs.")
    
    return collected


def save_urls_to_file(urls, append=True):
    """
    Save URLs to file with duplicate prevention
    """
    if append:
        existing = load_existing_urls()
        urls_to_save = [url for url in urls if url not in existing]
        
        if not urls_to_save:
            print("[!] All URLs already exist in file. Nothing to save.")
            return
        
        mode = 'a'
        print(f"[*] Appending {len(urls_to_save)} new URLs to {PHISHING_URLS_FILE}")
    else:
        urls_to_save = urls
        mode = 'w'
        print(f"[*] Writing {len(urls_to_save)} URLs to {PHISHING_URLS_FILE}")
    
    with open(PHISHING_URLS_FILE, mode) as f:
        for url in urls_to_save:
            f.write(url + "\n")
    
    print(f"[+] Saved {len(urls_to_save)} URLs to {PHISHING_URLS_FILE}")
    
    # Show total count
    total = len(load_existing_urls())
    print(f"[+] Total URLs in file: {total}")


def save_detailed_info(urls, details_dict):
    """Save detailed information about URLs in JSON format"""
    try:
        # Load existing details if file exists
        if os.path.exists(PHISHING_DETAILS_FILE):
            with open(PHISHING_DETAILS_FILE, 'r') as f:
                existing_details = json.load(f)
        else:
            existing_details = {}
        
        # Add new details
        existing_details.update(details_dict)
        
        # Save back to file
        with open(PHISHING_DETAILS_FILE, 'w') as f:
            json.dump(existing_details, f, indent=2)
        
        print(f"[+] Saved detailed info to {PHISHING_DETAILS_FILE}")
    except Exception as e:
        print(f"[!] Error saving details: {e}")


def option_1_collect_and_push():
    """Collect phishing URLs and push to GitHub"""
    try:
        count = int(input("[?] How many NEW phishing URLs do you want to collect? "))
    except ValueError:
        count = 100
    
    check_live = input("[?] Verify URLs are live? (y/n, default=y): ").strip().lower()
    check_live = check_live != 'n'
    
    fast_mode = input("[?] Use fast mode (skip slower sources)? (y/n, default=n): ").strip().lower()
    fast_mode = fast_mode == 'y'
    
    urls = get_active_phishing_urls(count, check_live=check_live, fast_mode=fast_mode)
    
    if urls:
        save_urls_to_file(urls, append=True)
        upload_to_github(PHISHING_URLS_FILE)
        print("[+] Successfully pushed to GitHub!")


def option_2_collect_only():
    """Collect phishing URLs without pushing to GitHub"""
    try:
        count = int(input("[?] How many NEW phishing URLs do you want to collect? "))
    except ValueError:
        count = 100
    
    check_live = input("[?] Verify URLs are live? (y/n, default=y): ").strip().lower()
    check_live = check_live != 'n'
    
    fast_mode = input("[?] Use fast mode (skip slower sources)? (y/n, default=n): ").strip().lower()
    fast_mode = fast_mode == 'y'
    
    urls = get_active_phishing_urls(count, check_live=check_live, fast_mode=fast_mode)
    
    if urls:
        save_urls_to_file(urls, append=True)


def option_3_bulk_collect():
    """Collect large number of URLs without live checking (fast)"""
    try:
        count = int(input("[?] How many URLs to collect? (default=500): "))
    except ValueError:
        count = 500
    
    print("[*] Fast mode: Collecting without live verification...")
    urls = get_active_phishing_urls(count, check_live=False, fast_mode=False)
    
    if urls:
        save_urls_to_file(urls, append=True)
        
        push = input("[?] Push to GitHub? (y/n): ").strip().lower()
        if push == 'y':
            upload_to_github(PHISHING_URLS_FILE)


def option_4_clear_and_recollect():
    """Clear existing file and start fresh"""
    if os.path.exists(PHISHING_URLS_FILE):
        confirm = input(f"[!] This will DELETE {PHISHING_URLS_FILE}. Continue? (y/n): ").strip().lower()
        if confirm != 'y':
            print("[*] Cancelled.")
            return
        os.remove(PHISHING_URLS_FILE)
        print(f"[+] Deleted {PHISHING_URLS_FILE}")
    
    try:
        count = int(input("[?] How many phishing URLs to collect? "))
    except ValueError:
        count = 100
    
    check_live = input("[?] Verify URLs are live? (y/n, default=y): ").strip().lower()
    check_live = check_live != 'n'
    
    urls = get_active_phishing_urls(count, check_live=check_live, fast_mode=False)
    
    if urls:
        save_urls_to_file(urls, append=False)


def option_5_verify_existing():
    """Verify existing URLs are still live"""
    existing = load_existing_urls()
    
    if not existing:
        print("[!] No existing URLs found.")
        return
    
    print(f"[*] Verifying {len(existing)} existing URLs...")
    
    live_urls = []
    dead_urls = []
    
    for i, url in enumerate(existing, 1):
        print(f"[*] Checking ({i}/{len(existing)}): {url[:60]}...")
        if is_url_live(url):
            print(f"[+] Still live: {url}")
            live_urls.append(url)
        else:
            print(f"[-] Dead: {url}")
            dead_urls.append(url)
        
        if i % 10 == 0:
            time.sleep(1)
    
    print(f"\n[+] Results: {len(live_urls)} live, {len(dead_urls)} dead")
    
    if dead_urls:
        remove = input("[?] Remove dead URLs from file? (y/n): ").strip().lower()
        if remove == 'y':
            with open(PHISHING_URLS_FILE, 'w') as f:
                for url in live_urls:
                    f.write(url + "\n")
            print(f"[+] Removed {len(dead_urls)} dead URLs. {len(live_urls)} remaining.")


def option_6_show_stats():
    """Show statistics about collected URLs"""
    existing = load_existing_urls()
    
    if not existing:
        print("[!] No URLs found in file.")
        return
    
    print(f"\n{'='*60}")
    print(f"PHISHING URL COLLECTION STATISTICS")
    print(f"{'='*60}")
    print(f"Total URLs collected: {len(existing)}")
    
    # Count by domain
    domains = {}
    for url in existing:
        try:
            domain = url.split('/')[2]
            domains[domain] = domains.get(domain, 0) + 1
        except:
            pass
    
    print(f"Unique domains: {len(domains)}")
    print(f"\nTop 10 domains:")
    for domain, count in sorted(domains.items(), key=lambda x: x[1], reverse=True)[:10]:
        print(f"  {domain}: {count} URLs")
    
    print(f"{'='*60}\n")


def main():
    # Disable SSL warnings for checking phishing sites
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
    print("""
╔════════════════════════════════════════════════════════════╗
║         PHISHING URL COLLECTOR - Security Research         ║
╚════════════════════════════════════════════════════════════╝

[?] Select an option:
1) Collect phishing URLs and push to GitHub
2) Collect only phishing URLs (no GitHub)
3) Bulk collect (fast, no live verification)
4) Clear existing file and start fresh
5) Verify existing URLs are still live
6) Show collection statistics
""")
    
    choice = input(">> ").strip()
    
    if choice == "1":
        option_1_collect_and_push()
    elif choice == "2":
        option_2_collect_only()
    elif choice == "3":
        option_3_bulk_collect()
    elif choice == "4":
        option_4_clear_and_recollect()
    elif choice == "5":
        option_5_verify_existing()
    elif choice == "6":
        option_6_show_stats()
    else:
        print("[!] Invalid choice. Exiting.")


if __name__ == "__main__":
    main()