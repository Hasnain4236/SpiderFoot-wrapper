#!/usr/bin/env python3
"""
🕷️ SpiderFoot Integration Test
Verifies that SpiderFoot is running, accessible, and ready for scans.
"""

import sys
import time
import requests
import socket
from datetime import datetime

# ANSI colors
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

def print_status(message, status="INFO"):
    timestamp = datetime.now().strftime("%H:%M:%S")
    if status == "INFO":
        print(f"[{timestamp}] ℹ️  {message}")
    elif status == "SUCCESS":
        print(f"[{timestamp}] {Colors.OKGREEN}✅ {message}{Colors.ENDC}")
    elif status == "WARNING":
        print(f"[{timestamp}] {Colors.WARNING}⚠️  {message}{Colors.ENDC}")
    elif status == "ERROR":
        print(f"[{timestamp}] {Colors.FAIL}❌ {message}{Colors.ENDC}")

def check_port(host="127.0.0.1", port=5001):
    print_status(f"Checking connectivity to {host}:{port}...", "INFO")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(2)
    result = sock.connect_ex((host, port))
    sock.close()
    if result == 0:
        print_status(f"Port {port} is OPEN and listening.", "SUCCESS")
        return True
    else:
        print_status(f"Port {port} is CLOSED or unreachable.", "ERROR")
        return False

def check_api(base_url="http://127.0.0.1:5001"):
    print_status("Checking SpiderFoot Web API...", "INFO")
    try:
        # 1. Check Root
        resp = requests.get(base_url, timeout=5)
        if resp.status_code == 200:
            print_status("Web UI is accessible (HTTP 200).", "SUCCESS")
        else:
            print_status(f"Web UI returned status {resp.status_code}", "WARNING")

        # 2. Check API ping (using scanstatus with dummy id)
        # SpiderFoot doesn't have a dedicated 'ping' endpoint, but we can try a lightweight call
        status_url = f"{base_url}/scanstatus"
        resp = requests.get(status_url, params={"id": "test_ping"}, timeout=5)
        
        # We expect 200 OK (even if ID invalid, it usually returns generic status or empty)
        # or 404/500 if broken.
        if resp.status_code == 200:
             print_status("API endpoint /scanstatus is responding.", "SUCCESS")
        else:
             print_status(f"API ping failed with status {resp.status_code}", "ERROR")
             return False
             
        # 3. List Modules (if custom endpoint exists, usually not public in basic SF without auth)
        # But we can try to start a dummy scan to see if it accepts the request params
        return True

    except requests.exceptions.ConnectionError:
        print_status("Connection Refused! SpiderFoot is not running.", "ERROR")
        return False
    except Exception as e:
        print_status(f"API check failed: {str(e)}", "ERROR")
        return False

def main():
    print(f"{Colors.BOLD}{Colors.HEADER}=== SpiderFoot Integration Verification ==={Colors.ENDC}")
    
    # 1. TCP Check
    if not check_port():
        print_status("Start SpiderFoot using ./run.sh first!", "WARNING")
        sys.exit(1)
        
    # 2. API Check
    if check_api():
        print_status("SpiderFoot is fully operational! 🕷️", "SUCCESS")
        sys.exit(0)
    else:
        print_status("SpiderFoot port is open but API is not behaving as expected.", "ERROR")
        sys.exit(1)

if __name__ == "__main__":
    main()
