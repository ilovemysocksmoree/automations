import os
import sys
import time
import shutil
import gc
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from pathlib import Path
from datetime import datetime
import subprocess

class DriveUploader:
    """Handles Google Drive uploads and folder management"""
    
    def __init__(self, base_drive_path):
        self.base_drive_path = base_drive_path
        self.validate_drive_path()
    
    def validate_drive_path(self):
        if not os.path.exists(self.base_drive_path):
            print(f"\n{'='*70}")
            print("ERROR: Google Drive Path Not Found!")
            print(f"{'='*70}")
            input("Press Enter to exit...")
            exit(1)
        print(f"✓ Google Drive path validated: {self.base_drive_path}")
    
    def create_drive_folder(self, folder_name):
        drive_folder = os.path.join(self.base_drive_path, folder_name)
        os.makedirs(drive_folder, exist_ok=True)
        return drive_folder
    
    def upload_files(self, source_folder, drive_folder, file_pattern="*"):
        source_path = Path(source_folder)
        uploaded_files = []
        failed_files = []
        
        if not source_path.exists():
            return uploaded_files, failed_files
        
        files = list(source_path.glob(file_pattern))
        if not files:
            return uploaded_files, failed_files
        
        print(f"\n  → Uploading {len(files)} file(s) to Google Drive...")
        
        for file_path in files:
            try:
                dest_path = os.path.join(drive_folder, file_path.name)
                shutil.copy2(str(file_path), dest_path)
                uploaded_files.append(file_path.name)
            except Exception as e:
                failed_files.append(file_path.name)
        
        print(f"    ✓ Uploaded: {len(uploaded_files)} files")
        return uploaded_files, failed_files


class URLFolderScanner:
    """Scans folders for URL text files"""
    
    def __init__(self, url_folders_path='url_folders'):
        self.url_folders_path = url_folders_path
        os.makedirs(url_folders_path, exist_ok=True)
    
    def read_urls_from_file(self, file_path):
        urls = []
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and not line.startswith('//'):
                        if line.startswith('http'):
                            urls.append(line)
        except Exception as e:
            print(f"  ⚠ Error reading {file_path}: {str(e)[:50]}")
        return urls
    
    def scan_folders_by_file(self):
        print(f"\n{'='*70}")
        print("SCANNING FOR URL FILES")
        print(f"{'='*70}")
        print(f"Base path: {os.path.abspath(self.url_folders_path)}\n")
        
        file_configs = []
        
        if not os.path.exists(self.url_folders_path):
            print(f"⚠ URL folders path not found: {self.url_folders_path}")
            return None
        
        subdirs = [d for d in Path(self.url_folders_path).iterdir() if d.is_dir()]
        
        if not subdirs:
            print("⚠ No folders found!")
            return None
        
        for folder_path in sorted(subdirs):
            folder_name = folder_path.name
            print(f"→ Scanning folder: {folder_name}")
            
            txt_files = list(folder_path.glob('*.txt'))
            
            if not txt_files:
                print(f"  ⚠ No .txt files found in {folder_name}\n")
                continue
            
            for txt_file in sorted(txt_files):
                print(f"  • Found: {txt_file.name}")
                urls = self.read_urls_from_file(txt_file)
                
                if urls:
                    file_base_name = txt_file.stem
                    drive_subfolder = f"{folder_name}_{file_base_name}"
                    
                    file_configs.append({
                        'folder_name': folder_name,
                        'file_name': txt_file.name,
                        'drive_subfolder': drive_subfolder,
                        'urls': urls,
                        'file_path': str(txt_file)
                    })
                    print(f"    Added {len(urls)} URL(s) → Drive: '{drive_subfolder}'")
                else:
                    print(f"    ⚠ No valid URLs found")
            print()
        
        if not file_configs:
            print("\n✗ No valid URL files found!")
            return None
        
        print(f"{'='*70}")
        print(f"✓ Found {len(file_configs)} file(s) to process")
        print(f"{'='*70}\n")
        
        return file_configs


class URLProcessor:
    def __init__(self, screenshot_folder='screenshots', download_folder='downloads'):
        self.screenshot_folder = screenshot_folder
        self.download_folder = download_folder
        self.driver = None
        self.script_dir = os.path.dirname(os.path.abspath(__file__))
        
        # IMPROVED SETTINGS
        self.max_retries = 1
        self.page_load_timeout = 20  # Increased timeout
        self.restart_interval = 50
        self.cleanup_wait = 2
        
        # Screenshot wait strategies
        self.wait_after_load = 3  # Wait for page to fully render
        self.wait_for_blocked = 2  # Wait for block page to display
        
        self.drive_uploader = None
        self.scanner = URLFolderScanner()
        
        self.global_stats = {
            'total_files': 0,
            'completed_files': 0,
            'total_urls': 0,
            'successful': 0,
            'failed': 0,
            'blocked': 0,
            'uploaded_files': 0,
            'browser_restarts': 0,
            'start_time': None
        }
        
        self.urls_since_restart = 0
        self.consecutive_crashes = 0
        
        os.makedirs(self.screenshot_folder, exist_ok=True)
        os.makedirs(self.download_folder, exist_ok=True)
    
    def setup_google_drive(self):
        print("\n" + "="*70)
        print("GOOGLE DRIVE CONFIGURATION")
        print("="*70)
        
        print("\nExamples:")
        print("  Windows: G:\\My Drive\\")
        print("  Mac/Linux: /Users/YourName/Google Drive/")
        
        while True:
            drive_path = input("\nEnter Google Drive path: ").strip().strip('"').strip("'")
            
            if not drive_path:
                print("  ⚠ Path cannot be empty")
                continue
            
            if os.path.exists(drive_path):
                self.drive_uploader = DriveUploader(drive_path)
                print(f"✓ Drive path accepted!")
                return True
            else:
                print(f"  ✗ Path not found: {drive_path}")
                retry = input("  Try again? (y/n): ").strip().lower()
                if retry != 'y':
                    return False
    
    def clear_local_folders(self):
        for folder in [self.screenshot_folder, self.download_folder]:
            for file in Path(folder).glob('*'):
                if file.is_file():
                    try:
                        file.unlink()
                    except:
                        pass
    
    def kill_chrome_processes(self):
        try:
            if sys.platform == 'win32':
                subprocess.run(['taskkill', '/F', '/IM', 'chrome.exe'], 
                             capture_output=True, timeout=5)
                subprocess.run(['taskkill', '/F', '/IM', 'chromedriver.exe'], 
                             capture_output=True, timeout=5)
            else:
                subprocess.run(['pkill', '-9', 'chrome'], 
                             capture_output=True, timeout=5)
                subprocess.run(['pkill', '-9', 'chromedriver'], 
                             capture_output=True, timeout=5)
        except:
            pass
    
    def aggressive_cleanup(self):
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
            self.driver = None
        
        time.sleep(0.5)
        self.kill_chrome_processes()
        gc.collect()
        time.sleep(self.cleanup_wait)
        self.urls_since_restart = 0
    
    def find_local_chromium(self):
        possible_paths = [
            os.path.join(self.script_dir, 'chromium', 'chrome-win64', 'chrome.exe'),
            os.path.join(self.script_dir, 'chromium', 'chrome.exe'),
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                return path
        
        print("\n✗ Chromium not found! Run 'python runmefirst.py'")
        return None
    
    def find_local_chromedriver(self):
        local_driver = os.path.join(self.script_dir, 'chromedriver.exe')
        if os.path.exists(local_driver):
            return local_driver
        print("\n✗ ChromeDriver not found! Run 'python runmefirst.py'")
        return None
    
    def is_driver_alive(self):
        if self.driver is None:
            return False
        try:
            _ = self.driver.current_url
            return True
        except:
            return False
    
    def setup_driver(self, verbose=True):
        """Setup browser with optimized settings for screenshots"""
        chromium_options = Options()
        
        chromium_path = self.find_local_chromium()
        chromedriver_path = self.find_local_chromedriver()
        
        if not chromium_path or not chromedriver_path:
            input("\nPress Enter to exit...")
            exit(1)
        
        chromium_options.binary_location = chromium_path
        if verbose:
            print(f"  ✓ Using Chromium: {chromium_path}")
        
        download_path = os.path.abspath(self.download_folder)
        prefs = {
            "download.default_directory": download_path,
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": False,
            "profile.default_content_setting_values.automatic_downloads": 1,
            # ENABLE IMAGES for better screenshots
            "profile.default_content_setting_values.images": 1,
            "profile.managed_default_content_settings.images": 1,
        }
        chromium_options.add_experimental_option("prefs", prefs)
        
        # Performance arguments
        chromium_options.add_argument('--no-sandbox')
        chromium_options.add_argument('--disable-dev-shm-usage')
        chromium_options.add_argument('--disable-gpu')
        chromium_options.add_argument('--disable-extensions')
        chromium_options.add_argument('--disable-popup-blocking')
        chromium_options.add_argument('--disable-blink-features=AutomationControlled')
        chromium_options.add_argument('--window-size=1920,1080')  # Full HD for better screenshots
        chromium_options.add_argument('--start-maximized')
        
        service = Service(
            executable_path=chromedriver_path,
            service_args=['--verbose', f'--log-path=NUL']
        )
        
        max_attempts = 2
        for attempt in range(max_attempts):
            try:
                if verbose:
                    print(f"  → Initializing browser (attempt {attempt + 1}/{max_attempts})...")
                
                self.driver = webdriver.Chrome(service=service, options=chromium_options)
                self.driver.set_page_load_timeout(self.page_load_timeout)
                self.driver.set_script_timeout(self.page_load_timeout)
                
                if verbose:
                    print(f"  ✓ Browser ready!\n")
                
                self.urls_since_restart = 0
                self.global_stats['browser_restarts'] += 1
                return True
                
            except Exception as e:
                if verbose:
                    print(f"  ✗ Failed: {str(e)[:60]}")
                
                if attempt < max_attempts - 1:
                    self.aggressive_cleanup()
                    time.sleep(2)
        
        return False
    
    def check_and_restart_browser(self, force=False):
        if not self.is_driver_alive():
            print(f"\n  🔄 Browser crashed, restarting...")
            self.consecutive_crashes += 1
            self.aggressive_cleanup()
            return self.setup_driver(verbose=False)
        
        if force or self.urls_since_restart >= self.restart_interval:
            print(f"\n  🔄 Scheduled restart ({self.urls_since_restart} URLs)")
            self.aggressive_cleanup()
            return self.setup_driver(verbose=False)
        
        return True
    
    def wait_for_page_ready(self, timeout=5):
        """Wait for page to be in a stable state"""
        try:
            # Wait for document ready state
            WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
            return True
        except:
            return False
    
    def capture_screenshot_with_retry(self, screenshot_path, is_blocked=False):
        """Capture screenshot with proper wait time and retry logic"""
        wait_time = self.wait_for_blocked if is_blocked else self.wait_after_load
        
        # Wait for page to settle
        time.sleep(wait_time)
        
        # Try to wait for page ready
        self.wait_for_page_ready(timeout=3)
        
        # Additional small wait for rendering
        time.sleep(0.5)
        
        # Take screenshot
        try:
            if self.is_driver_alive():
                self.driver.save_screenshot(screenshot_path)
                
                # Verify screenshot is not blank
                if os.path.exists(screenshot_path):
                    size = os.path.getsize(screenshot_path)
                    if size > 5000:  # More than 5KB means likely not blank
                        return True
                    else:
                        # Try one more time with longer wait
                        time.sleep(2)
                        self.driver.save_screenshot(screenshot_path)
                        return True
        except Exception as e:
            print(f" [Screenshot Error: {str(e)[:30]}]", end='')
        
        return False
    
    def process_url(self, url, index, retry_count=0):
        """Process URL with improved screenshot capture"""
        screenshot_name = f"P{index:04d}.png"
        screenshot_path = os.path.join(self.screenshot_folder, screenshot_name)
        
        # Check browser health
        if not self.check_and_restart_browser():
            print(f"[{index:04d}] ✗ Browser unavailable")
            return False
        
        retry_suffix = f" R{retry_count}" if retry_count > 0 else ""
        url_short = url[:45] + '...' if len(url) > 45 else url
        print(f"[{index:04d}]{retry_suffix} {url_short}", end=' ')
        
        is_blocked = False
        page_loaded = False
        
        try:
            # Try to load the page
            try:
                self.driver.get(url)
                page_loaded = True
                print("✓", end='')
                
            except TimeoutException:
                # Page timed out - likely blocked or slow
                print("⏱", end='')
                is_blocked = True
                self.global_stats['blocked'] += 1
                
            except WebDriverException as e:
                error_str = str(e).lower()
                
                # Check if browser crashed
                if 'session' in error_str or 'chrome not reachable' in error_str:
                    print("💀", end='')
                    self.consecutive_crashes += 1
                    
                    if retry_count < self.max_retries:
                        self.aggressive_cleanup()
                        if self.setup_driver(verbose=False):
                            return self.process_url(url, index, retry_count + 1)
                    
                    # Still try to capture what we can
                    is_blocked = True
                else:
                    print("⚠", end='')
                    is_blocked = True
            
            # ALWAYS capture screenshot
            screenshot_success = self.capture_screenshot_with_retry(screenshot_path, is_blocked)
            
            if screenshot_success:
                print(" → Screenshot ✓")
            else:
                print(" → Screenshot ✗")
            
            self.urls_since_restart += 1
            
            if page_loaded and not is_blocked:
                self.global_stats['successful'] += 1
            else:
                self.global_stats['failed'] += 1
            
            return True
            
        except KeyboardInterrupt:
            raise
            
        except Exception as e:
            error_msg = str(e)[:25]
            print(f" → ✗ {error_msg}")
            
            # Try to capture screenshot anyway
            try:
                self.driver.save_screenshot(screenshot_path)
            except:
                pass
            
            if retry_count < self.max_retries:
                time.sleep(1)
                return self.process_url(url, index, retry_count + 1)
            
            self.global_stats['failed'] += 1
            return False
        
        finally:
            # Small delay between URLs
            time.sleep(0.5)
    
    def process_single_file(self, file_config, file_number, total_files):
        """Process URLs from a single text file"""
        folder_name = file_config['folder_name']
        file_name = file_config['file_name']
        drive_subfolder = file_config['drive_subfolder']
        urls = file_config['urls']
        
        print("\n" + "="*70)
        print(f"FILE {file_number}/{total_files}: {folder_name}/{file_name}")
        print(f"URLs: {len(urls)} | Drive: {drive_subfolder}")
        print("="*70)
        
        # Clear local folders
        self.clear_local_folders()
        
        # Create Drive folder
        drive_folder = self.drive_uploader.create_drive_folder(drive_subfolder)
        
        # Reset crash counter
        self.consecutive_crashes = 0
        
        # Start browser
        print("\n→ Starting browser...")
        if not self.setup_driver():
            print("  ✗ Failed to start browser")
            return 0, len(urls)
        
        # Track stats
        file_successful = 0
        file_failed = 0
        
        # Process each URL
        for idx, url in enumerate(urls, start=1):
            if self.process_url(url, idx):
                file_successful += 1
            else:
                file_failed += 1
        
        # Upload to Drive
        print(f"\n→ Uploading to Drive: {drive_subfolder}")
        screenshots_up, _ = self.drive_uploader.upload_files(
            self.screenshot_folder, drive_folder, "*.png"
        )
        downloads_up, _ = self.drive_uploader.upload_files(
            self.download_folder, drive_folder, "*"
        )
        
        total_uploaded = len(screenshots_up) + len(downloads_up)
        self.global_stats['uploaded_files'] += total_uploaded
        
        print(f"\n{'='*70}")
        print(f"FILE COMPLETE: {file_name}")
        print(f"Success: {file_successful} | Failed: {file_failed} | Uploaded: {total_uploaded}")
        if self.global_stats['blocked'] > 0:
            print(f"Blocked/Timeout: {self.global_stats['blocked']}")
        print(f"{'='*70}")
        
        # Cleanup
        self.aggressive_cleanup()
        
        return file_successful, file_failed
    
    def run(self):
        """Main execution"""
        print("\n" + "="*70)
        print("IMPROVED URL SCREENSHOT PROCESSOR")
        print("="*70)
        print(f"\nSettings:")
        print(f"  • Page timeout: {self.page_load_timeout}s")
        print(f"  • Wait after load: {self.wait_after_load}s")
        print(f"  • Wait for blocked: {self.wait_for_blocked}s")
        print(f"  • Browser restart: Every {self.restart_interval} URLs")
        print(f"  • Images: Enabled for better screenshots")
        print("="*70)
        
        # Scan for files
        file_configs = self.scanner.scan_folders_by_file()
        if not file_configs:
            input("\nPress Enter to exit...")
            return
        
        # Setup Drive
        if not self.setup_google_drive():
            return
        
        # Calculate totals
        self.global_stats['total_files'] = len(file_configs)
        self.global_stats['total_urls'] = sum(len(f['urls']) for f in file_configs)
        self.global_stats['start_time'] = datetime.now()
        
        print(f"\n{'='*70}")
        print(f"EXECUTION PLAN")
        print(f"{'='*70}")
        print(f"Total Files: {self.global_stats['total_files']}")
        print(f"Total URLs: {self.global_stats['total_urls']}")
        print(f"{'='*70}\n")
        
        input("Press Enter to start...")
        
        try:
            # Process each file
            for idx, file_config in enumerate(file_configs, start=1):
                self.process_single_file(file_config, idx, len(file_configs))
                self.global_stats['completed_files'] += 1
            
            # Final summary
            elapsed = datetime.now() - self.global_stats['start_time']
            
            print("\n" + "="*70)
            print("✅ ALL FILES PROCESSED!")
            print("="*70)
            print(f"Files: {self.global_stats['completed_files']}/{self.global_stats['total_files']}")
            print(f"URLs Processed: {self.global_stats['successful'] + self.global_stats['failed']}/{self.global_stats['total_urls']}")
            print(f"Successful: {self.global_stats['successful']}")
            print(f"Failed/Blocked: {self.global_stats['failed']}")
            print(f"Files Uploaded: {self.global_stats['uploaded_files']}")
            print(f"Time: {elapsed}")
            print("="*70)
            
        except KeyboardInterrupt:
            print("\n\n" + "="*70)
            print("⚠️ INTERRUPTED BY USER")
            print("="*70)
            print(f"Files: {self.global_stats['completed_files']}/{self.global_stats['total_files']}")
            print(f"URLs: {self.global_stats['successful'] + self.global_stats['failed']}/{self.global_stats['total_urls']}")
            print("="*70)
        
        finally:
            print("\nFinal cleanup...")
            self.aggressive_cleanup()
            print("✓ Done!")


if __name__ == "__main__":
    print("\n" + "="*70)
    print("IMPROVED URL SCREENSHOT PROCESSOR")
    print("="*70)
    print("\nKey Improvements:")
    print("  ✓ Longer page load timeout (20s)")
    print("  ✓ Proper wait for page rendering (3s)")
    print("  ✓ Wait for blocked pages (2s)")
    print("  ✓ Images enabled for complete screenshots")
    print("  ✓ Full HD window size (1920x1080)")
    print("  ✓ Screenshot verification (checks file size)")
    print("  ✓ Retry logic for failed screenshots")
    print("="*70 + "\n")
    
    processor = URLProcessor()
    processor.run()
    
    input("\nPress Enter to exit...")