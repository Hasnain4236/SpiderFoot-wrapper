
import requests
import json
import time
import logging
from typing import Optional, List, Dict, Any
from config import settings

logger = logging.getLogger("osint.scout.spiderfoot")

class SpiderFootClient:
    """
    Client for interacting with the SpiderFoot Web API (running locally).
    """

    def __init__(self, base_url: str = "http://127.0.0.1:5001"):
        self.base_url = base_url.rstrip("/")
        # Common headers
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }

    def start_scan(self, target: str, scan_name: str, modules: Optional[List[str]] = None) -> Optional[str]:
        """
        Start a new scan.
        Returns the scan ID if successful, None otherwise.
        """
        url = f"{self.base_url}/startscan"
        
        # If no modules specified, use a default set or "all" (though explicit is better)
        # SpiderFoot API expects comma-separated string for modulelist
        module_str = ",".join(modules) if modules else "all"
        
        payload = {
            "scanname": scan_name,
            "scantarget": target,
            "modulelist": module_str,
            "typelist": "",  # restrictions by type, usually empty to allow all
            "usecase": ""    # e.g. 'all', 'footprint', 'investigate', 'passive'
        }

        try:
            # Note: valid SpiderFoot API often accepts form data or params for startscan depending on version
            # Let's try requests.post with data for form-encoded which is common for SF
            # SpiderFoot startscan typically returns a 303 Redirect or HTML containing the ID
            # Use allow_redirects=False to catch the Location header
            response = requests.post(url, data=payload, timeout=10, allow_redirects=False)
            
            if response.status_code in [200, 302, 303]:
                # Check Location header first for ID (e.g. /scaninfo?id=F19257D4)
                location = response.headers.get("Location", "")
                if "id=" in location:
                    return location.split("id=")[1].split("&")[0]
                
                # Check directly if we got an ID (simple string) or JSON
                try:
                    resp_json = response.json()
                    return resp_json.get("id")
                except json.JSONDecodeError:
                    return response.text.strip()
            else:
                logger.error(f"Failed to start scan. Status: {response.status_code}, Body: {response.text}")
                return None
        except Exception as e:
            logger.error(f"Error starting scan: {e}")
            return None

    def get_scan_status(self, scan_id: str) -> str:
        """
        Get the status of a scan.
        Returns: STARTING, RUNNING, FINISHED, ABORTED, ERROR, or UNKNOWN
        """
        # SpiderFoot 4.0+ doesn't have a simple /scanstatus endpoint.
        # We use /scanopts which returns JSON including meta info with status.
        url = f"{self.base_url}/scanopts"
        try:
            response = requests.get(url, params={"id": scan_id}, timeout=5)
            if response.status_code == 200:
                data = response.json()
                # meta structure: [name, target, id, start_time, end_time, status]
                if "meta" in data and len(data["meta"]) > 5:
                    return data["meta"][5]
            return "UNKNOWN"
        except Exception as e:
            logger.error(f"Error checking status for {scan_id}: {e}")
            return "ERROR"

    def get_scan_results(self, scan_id: str) -> List[Dict[str, Any]]:
        """
        Get all event results for a scan.
        """
        # /scaneventresults?id=ID
        url = f"{self.base_url}/scaneventresults"
        try:
            response = requests.get(url, params={"id": scan_id}, timeout=30)
            if response.status_code == 200:
                return response.json()
            return []
        except Exception as e:
            logger.error(f"Error fetching results for {scan_id}: {e}")
            return []
            
    def stop_scan(self, scan_id: str):
        """Abort a running scan."""
        url = f"{self.base_url}/stopscan"
        try:
            requests.get(url, params={"id": scan_id}, timeout=5)
        except Exception:
            pass

    def list_modules(self) -> List[Dict[str, str]]:
        """List available modules."""
        # This might vary, but /modules usually lists them
        # Or scraping from the config. 
        # For now, we'll assume we know the modules or use "all".
        pass

    # ─── Event Type Mapping ───────────────────────────────────────────────

    EVENT_MAP = {
        # Identity / Social
        "HUMAN_NAME": "person",
        "USERNAME": "username",
        "PHONE_NUMBER": "phone",
        "EMAILADDR": "email",
        "SOCIAL_MEDIA": "social",
        
        # Infrastructure
        "IP_ADDRESS": "ip",
        "INTERNET_NAME": "domain",
        "DOMAIN_NAME": "domain",
        "AFFILIATE_INTERNET_NAME": "domain",
        "AFFILIATE_IPADDR": "ip",
        "NETBLOCK_OWNER": "org",
        "BGP_AS_OWNER": "org",
        "S3_BUCKET": "bucket",
        "TCP_PORT_OPEN": "service",
        "WEBSERVER_BANNER": "service",
        "WEBSERVER_TECHNOLOGY": "technology",
        "DNS_TEXT": "dns",
        "DNS_MX": "dns",
        "DNS_NS": "dns",
        
        # Threats / Risks
        "MALICIOUS_IPADDR": "threat",
        "MALICIOUS_INTERNET_NAME": "threat",
        "MALICIOUS_AFFILIATE_INTERNET_NAME": "threat",
        "MALICIOUS_AFFILIATE_IPADDR": "threat",
        "LEAKED_CREDENTIAL": "breach",
        "LEAKED_EMAIL": "breach",
        "VULNERABILITY_GENERAL": "vulnerability",
        "VULNERABILITY_CVE_CRITICAL": "vulnerability",
        "VULNERABILITY_CVE_HIGH": "vulnerability",
        "BLACKLISTED_INTERNET_NAME": "threat",
        
        # Metadata / Other
        "GEOINFO": "geolocation",
        "RAW_RIR_DATA": "metadata",
        "WHOIS_INFO": "whois",
        "SSL_CERTIFICATE_ISSUED": "certificate",
        "SSL_CERTIFICATE_ISSUER": "certificate",
        "PGP_KEY": "crypto",
        "BITCOIN_ADDRESS": "crypto",
        "ETHEREUM_ADDRESS": "crypto",
    }
    
    @classmethod
    def map_event_type(cls, sf_type: str) -> str:
        """Map SpiderFoot event type to our internal type."""
        return cls.EVENT_MAP.get(sf_type, "unknown")

