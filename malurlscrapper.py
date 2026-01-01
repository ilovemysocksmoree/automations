import os
import requests
from dotenv import load_dotenv
from github_uploader import upload_to_github

# Load .env variables
load_dotenv()

# API key for MalwareBazaar
MALWAREBAZAAR_API_KEY = os.getenv("MALWAREBAZAAR_AUTH_KEY")
MALSHARE_API_KEY = os.getenv("MALSHARE_API_KEY")

# Constants
MALICIOUS_URLS_FILE = "malicious_urls.txt"
COMPRESSED_DIR = "compressed_samples"

# Headers
HEADERS_WITH_AUTH = {
    'Content-Type': 'application/x-www-form-urlencoded',
    'User-Agent': 'Mozilla/5.0',
    'Auth-Key': MALWAREBAZAAR_API_KEY
}

HEADERS_THREATFOX = {
    'Content-Type': 'application/json'
}


def is_url_live(url):
    try:
        response = requests.head(url, timeout=5, allow_redirects=True)
        return response.status_code < 400
    except Exception as e:
        print(f"[-] Exception checking URL {url}: {e}")
        return False


def fetch_urls_from_malwarebazaar():
    print("[*] Fetching URLs from MalwareBazaar...")
    url = "https://mb-api.abuse.ch/api/v1/"
    data = {'query': 'get_recent'}
    try:
        response = requests.post(url, data=data, headers=HEADERS_WITH_AUTH, timeout=10)
        response.raise_for_status()
        json_data = response.json()
        entries = json_data.get('data', [])
        urls = []
        for entry in entries:
            if 'urls' in entry and entry['urls']:
                urls.extend(entry['urls'])
            elif 'sample_url' in entry:
                urls.append(entry['sample_url'])
        return urls
    except Exception as e:
        print(f"[!] Error fetching from MalwareBazaar: {e}")
        return []


def fetch_urls_from_urlhaus():
    print("[*] Fetching URLs from URLHaus...")
    try:
        url = "https://urlhaus.abuse.ch/downloads/text/"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        lines = response.text.splitlines()
        urls = [line for line in lines if line and not line.startswith("#")]
        return urls
    except Exception as e:
        print(f"[!] Error fetching from URLHaus: {e}")
        return []


def fetch_urls_from_threatfox():
    print("[*] Fetching URLs from ThreatFox...")
    try:
        url = "https://threatfox.abuse.ch/api/v1/"
        payload = {"query": "fetch_recent"}
        response = requests.post(url, json=payload, headers=HEADERS_THREATFOX, timeout=10)
        response.raise_for_status()
        data = response.json().get("data", [])
        urls = [i['ioc'] for i in data if i['ioc_type'] == 'url']
        return urls
    except Exception as e:
        print(f"[!] Error fetching from ThreatFox: {e}")
        return []


def get_active_urls(target_count):
    collected = []
    print("[*] Collecting only live and working URLs...")
    
    sources = [
        fetch_urls_from_malwarebazaar,
        fetch_urls_from_urlhaus,
        fetch_urls_from_threatfox
    ]

    for source in sources:
        if len(collected) >= target_count:
            break
        urls = source()
        for url in urls:
            if len(collected) >= target_count:
                break
            if url and url.startswith("http") and url not in collected:
                if is_url_live(url):
                    print(f"[+] Live: {url}")
                    collected.append(url)
                else:
                    print(f"[-] Dead: {url}")

    if not collected:
        print("[!] No working URLs found from trusted sources.")
    else:
        print(f"[+] Collected {len(collected)} verified live URLs.")
    return collected


def save_urls_to_file(urls):
    with open(MALICIOUS_URLS_FILE, 'w') as f:
        for url in urls:
            f.write(url + "\n")
    print(f"[+] Saved {len(urls)} URLs to {MALICIOUS_URLS_FILE}")

def download_compressed_samples():
    print("[*] Downloading compressed malware samples...")
    os.makedirs(COMPRESSED_DIR, exist_ok=True)
    url = "https://mb-api.abuse.ch/api/v1/"
    data = {'query': 'get_recent'}
    try:
        response = requests.post(url, data=data, headers=HEADERS_WITH_AUTH, timeout=10)
        response.raise_for_status()
        entries = response.json().get('data', [])
        for entry in entries:
            sha256 = entry.get('sha256')
            if not sha256:
                continue
            download_data = {'query': 'get_file', 'sha256_hash': sha256}
            file_response = requests.post(url, data=download_data, headers=HEADERS_WITH_AUTH, timeout=20)
            if file_response.status_code == 200:
                file_path = os.path.join(COMPRESSED_DIR, f"{sha256}.zip")
                with open(file_path, 'wb') as f:
                    f.write(file_response.content)
                print(f"[+] Downloaded: {file_path}")
            else:
                print(f"[-] Failed to download {sha256} (Status: {file_response.status_code})")
    except Exception as e:
        print(f"[!] Error downloading samples: {e}")


def option_1_collect_urls_and_push():
    try:
        count = int(input("[?] How many URLs do you want to collect? "))
    except ValueError:
        count = 50
    urls = get_active_urls(count)
    save_urls_to_file(urls)
    upload_to_github(MALICIOUS_URLS_FILE)


def option_2_collect_compressed_and_push():
    download_compressed_samples()
    upload_to_github(COMPRESSED_DIR, is_folder=True)


def option_3_collect_only_urls():
    try:
        count = int(input("[?] How many URLs do you want to collect? "))
    except ValueError:
        count = 50
    urls = get_active_urls(count)
    save_urls_to_file(urls)


def option_4_collect_only_compressed():
    download_compressed_samples()


def main():
    print("""
[?] Select an option:
1) Collect malicious URLs and push to GitHub
2) Collect compressed malicious files and push to GitHub
3) Collect only malicious URLs (no GitHub)
4) Collect only compressed malicious files (no GitHub)
""")
    choice = input(">> ").strip()

    if choice == "1":
        option_1_collect_urls_and_push()
    elif choice == "2":
        option_2_collect_compressed_and_push()
    elif choice == "3":
        option_3_collect_only_urls()
    elif choice == "4":
        option_4_collect_only_compressed()
    else:
        print("[!] Invalid choice. Exiting.")


if __name__ == "__main__":
    main()
