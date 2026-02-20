"""
🌐 WebIntelCollector — Lightweight OSINT Fallback Scanner
Gathers intelligence from public sources when SpiderFoot is not available.
Uses DNS lookups, HTTP probing, and web scraping for real-time data.
"""

import socket
import ssl
import json
import logging
import re
from datetime import datetime, timezone, timedelta
from typing import Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from config import settings
from .scanner import ScanEntity, ScanResult

logger = logging.getLogger("osint.scout.web")

# Common headers to avoid bot detection
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


class WebIntelCollector:
    """
    Collects OSINT data from public sources without SpiderFoot.
    Supports: domains, IPs, emails, usernames.
    """

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.session.verify = False  # OSINT scanner — accept all certs
        self.timeout = 10
        self.freshness_cutoff = datetime.now(timezone.utc) - timedelta(hours=settings.FRESHNESS_HOURS)

        # Suppress InsecureRequestWarning for OSINT scanning
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    def collect(self, target: str, scan_type: str) -> ScanResult:
        """Main collection method — routes to appropriate scanner."""
        result = ScanResult(
            target=target,
            scan_type=scan_type,
            scanner_used="web_intel"
        )

        try:
            if scan_type == "domain":
                self._scan_domain(target, result)
            elif scan_type == "ip":
                self._scan_ip(target, result)
            elif scan_type == "email":
                self._scan_email(target, result)
            elif scan_type == "username":
                self._scan_username(target, result)
            else:
                self._scan_domain(target, result)
        except Exception as e:
            result.errors.append(f"Web intel error: {str(e)}")
            result.status = "partial"
            logger.error(f"❌ Collection error for {target}: {e}")

        logger.info(f"📊 Web intel: {result.summary()}")
        return result

    # ── Domain Scanner ───────────────────────────────────────

    def _scan_domain(self, domain: str, result: ScanResult):
        """Comprehensive domain intelligence gathering."""
        # DNS Resolution
        self._dns_lookup(domain, result)

        # HTTP/HTTPS Probing
        self._http_probe(domain, result)

        # SSL Certificate Analysis
        self._ssl_analysis(domain, result)

        # Web Content Scraping
        self._scrape_website(domain, result)

        # Subdomain Discovery (common prefixes)
        self._discover_subdomains(domain, result)

    def _dns_lookup(self, domain: str, result: ScanResult):
        """Resolve DNS records for the domain."""
        try:
            # A records
            ips = socket.getaddrinfo(domain, None, socket.AF_INET)
            seen_ips = set()
            for ip_info in ips:
                ip = ip_info[4][0]
                if ip not in seen_ips:
                    seen_ips.add(ip)
                    result.entities.append(ScanEntity(
                        entity_type="ip",
                        value=ip,
                        source="dns_lookup",
                        confidence="high",
                        metadata={"record_type": "A", "domain": domain}
                    ))

            # Reverse DNS
            for ip in seen_ips:
                try:
                    hostname = socket.gethostbyaddr(ip)[0]
                    if hostname != domain:
                        result.entities.append(ScanEntity(
                            entity_type="domain",
                            value=hostname,
                            source="reverse_dns",
                            confidence="medium",
                            metadata={"ip": ip}
                        ))
                except socket.herror:
                    pass

        except socket.gaierror as e:
            result.errors.append(f"DNS lookup failed: {e}")
            logger.warning(f"⚠️  DNS lookup failed for {domain}: {e}")

    def _http_probe(self, domain: str, result: ScanResult):
        """Probe HTTP/HTTPS and collect response metadata."""
        for scheme in ["https", "http"]:
            url = f"{scheme}://{domain}"
            try:
                resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
                result.entities.append(ScanEntity(
                    entity_type="url",
                    value=resp.url,
                    source="http_probe",
                    confidence="high",
                    metadata={
                        "status_code": resp.status_code,
                        "server": resp.headers.get("Server", "unknown"),
                        "content_type": resp.headers.get("Content-Type", ""),
                        "headers": dict(resp.headers),
                    }
                ))

                # Detect technologies from headers
                server = resp.headers.get("Server", "")
                powered_by = resp.headers.get("X-Powered-By", "")
                if server:
                    result.entities.append(ScanEntity(
                        entity_type="technology",
                        value=server,
                        source="http_headers",
                        confidence="high",
                        metadata={"header": "Server"}
                    ))
                if powered_by:
                    result.entities.append(ScanEntity(
                        entity_type="technology",
                        value=powered_by,
                        source="http_headers",
                        confidence="high",
                        metadata={"header": "X-Powered-By"}
                    ))

                break  # Stop after first successful probe

            except requests.RequestException:
                continue

    def _ssl_analysis(self, domain: str, result: ScanResult):
        """Analyze SSL certificate for intelligence."""
        try:
            ctx = ssl.create_default_context()
            with ctx.wrap_socket(socket.socket(), server_hostname=domain) as s:
                s.settimeout(self.timeout)
                s.connect((domain, 443))
                cert = s.getpeercert()

            if cert:
                # Extract organization
                subject = dict(x[0] for x in cert.get("subject", []))
                issuer = dict(x[0] for x in cert.get("issuer", []))

                org = subject.get("organizationName", "")
                if org:
                    result.entities.append(ScanEntity(
                        entity_type="org",
                        value=org,
                        source="ssl_certificate",
                        confidence="high",
                        metadata={"cert_issuer": issuer.get("organizationName", "")}
                    ))

                # Extract SANs (Subject Alternative Names)
                sans = cert.get("subjectAltName", [])
                for san_type, san_value in sans:
                    if san_type == "DNS" and san_value != domain:
                        result.entities.append(ScanEntity(
                            entity_type="domain",
                            value=san_value,
                            source="ssl_san",
                            confidence="high",
                            metadata={"parent_domain": domain}
                        ))

        except Exception as e:
            logger.debug(f"SSL analysis skipped for {domain}: {e}")

    def _scrape_website(self, domain: str, result: ScanResult):
        """Scrape the website for emails, links, and metadata."""
        try:
            resp = self.session.get(f"https://{domain}", timeout=self.timeout)
            if resp.status_code != 200:
                resp = self.session.get(f"http://{domain}", timeout=self.timeout)

            soup = BeautifulSoup(resp.text, "html.parser")

            # Extract page title
            title = soup.find("title")
            if title:
                result.entities.append(ScanEntity(
                    entity_type="metadata",
                    value=title.string.strip() if title.string else "",
                    source="web_scrape",
                    confidence="high",
                    metadata={"field": "title", "domain": domain}
                ))

            # Extract emails from page
            email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
            emails = set(re.findall(email_pattern, resp.text))
            for email in emails:
                # Filter out common false positives
                if not any(fp in email.lower() for fp in ["example.com", "sentry.io", "wixpress"]):
                    result.entities.append(ScanEntity(
                        entity_type="email",
                        value=email,
                        source="web_scrape",
                        confidence="medium",
                        metadata={"found_on": domain}
                    ))

            # Extract external links
            seen_domains = {domain}
            for link in soup.find_all("a", href=True):
                href = link["href"]
                if href.startswith("http"):
                    parsed = urlparse(href)
                    link_domain = parsed.netloc
                    if link_domain and link_domain not in seen_domains:
                        seen_domains.add(link_domain)
                        result.entities.append(ScanEntity(
                            entity_type="domain",
                            value=link_domain,
                            source="web_link",
                            confidence="low",
                            metadata={"link_text": link.get_text(strip=True)[:100], "url": href}
                        ))

            # Extract social media links
            social_patterns = {
                "twitter": r"twitter\.com/([a-zA-Z0-9_]+)",
                "linkedin": r"linkedin\.com/(?:in|company)/([a-zA-Z0-9_-]+)",
                "github": r"github\.com/([a-zA-Z0-9_-]+)",
                "facebook": r"facebook\.com/([a-zA-Z0-9._-]+)",
                "instagram": r"instagram\.com/([a-zA-Z0-9._-]+)",
            }
            for platform, pattern in social_patterns.items():
                matches = re.findall(pattern, resp.text)
                for match in set(matches):
                    result.entities.append(ScanEntity(
                        entity_type="social",
                        value=f"{platform}:{match}",
                        source="web_scrape",
                        confidence="medium",
                        metadata={"platform": platform, "handle": match}
                    ))

            # Extract meta tags
            for meta in soup.find_all("meta"):
                name = meta.get("name", meta.get("property", "")).lower()
                content = meta.get("content", "")
                if name in ["description", "og:description", "author", "og:title"] and content:
                    result.entities.append(ScanEntity(
                        entity_type="metadata",
                        value=content[:300],
                        source="meta_tag",
                        confidence="medium",
                        metadata={"tag": name, "domain": domain}
                    ))

        except Exception as e:
            result.errors.append(f"Web scrape failed: {str(e)[:200]}")
            logger.warning(f"⚠️  Scrape failed for {domain}: {e}")

    def _discover_subdomains(self, domain: str, result: ScanResult):
        """Check common subdomains."""
        common_subs = [
            "www", "mail", "ftp", "api", "dev", "staging", "admin",
            "blog", "shop", "app", "cdn", "docs", "portal", "test",
            "m", "mobile", "vpn", "remote", "git", "ci",
        ]

        for sub in common_subs:
            subdomain = f"{sub}.{domain}"
            try:
                socket.getaddrinfo(subdomain, None, socket.AF_INET)
                result.entities.append(ScanEntity(
                    entity_type="domain",
                    value=subdomain,
                    source="subdomain_enum",
                    confidence="high",
                    metadata={"parent": domain, "prefix": sub}
                ))
            except socket.gaierror:
                continue

    # ── IP Scanner ───────────────────────────────────────────

    def _scan_ip(self, ip: str, result: ScanResult):
        """Gather intelligence on an IP address."""
        # Reverse DNS
        try:
            hostname = socket.gethostbyaddr(ip)[0]
            result.entities.append(ScanEntity(
                entity_type="domain",
                value=hostname,
                source="reverse_dns",
                confidence="high",
                metadata={"ip": ip}
            ))
        except socket.herror:
            pass

        # GeoIP via ip-api.com (free, no key required)
        try:
            resp = self.session.get(
                f"http://ip-api.com/json/{ip}?fields=status,country,regionName,city,isp,org,as,query",
                timeout=self.timeout
            )
            if resp.status_code == 200:
                data = resp.json()
                if data.get("status") == "success":
                    result.entities.append(ScanEntity(
                        entity_type="geolocation",
                        value=f"{data.get('city', '')}, {data.get('regionName', '')}, {data.get('country', '')}",
                        source="geoip",
                        confidence="high",
                        metadata=data
                    ))
                    if data.get("org"):
                        result.entities.append(ScanEntity(
                            entity_type="org",
                            value=data["org"],
                            source="geoip",
                            confidence="medium",
                            metadata={"ip": ip, "isp": data.get("isp", "")}
                        ))
                    if data.get("as"):
                        result.entities.append(ScanEntity(
                            entity_type="asn",
                            value=data["as"],
                            source="geoip",
                            confidence="high",
                            metadata={"ip": ip}
                        ))
        except Exception as e:
            logger.debug(f"GeoIP lookup failed for {ip}: {e}")

        # Port scan (common ports only)
        self._quick_port_scan(ip, result)

    def _quick_port_scan(self, ip: str, result: ScanResult):
        """Quick scan of common ports."""
        common_ports = {
            21: "FTP", 22: "SSH", 25: "SMTP", 53: "DNS",
            80: "HTTP", 110: "POP3", 143: "IMAP", 443: "HTTPS",
            993: "IMAPS", 995: "POP3S", 3306: "MySQL", 5432: "PostgreSQL",
            6379: "Redis", 8080: "HTTP-Alt", 8443: "HTTPS-Alt", 27017: "MongoDB",
        }

        for port, service in common_ports.items():
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(1)
                conn = sock.connect_ex((ip, port))
                if conn == 0:
                    result.entities.append(ScanEntity(
                        entity_type="service",
                        value=f"{service} ({port})",
                        source="port_scan",
                        confidence="high",
                        metadata={"ip": ip, "port": port, "service": service}
                    ))
                sock.close()
            except Exception:
                continue

    # ── Email Scanner ────────────────────────────────────────

    def _scan_email(self, email: str, result: ScanResult):
        """Gather intelligence on an email address."""
        domain = email.split("@")[1]

        # Add email domain as entity
        result.entities.append(ScanEntity(
            entity_type="domain",
            value=domain,
            source="email_parse",
            confidence="high",
            metadata={"email": email}
        ))

        # Scan the email domain
        self._dns_lookup(domain, result)

        # Check for Gravatar (profile existence)
        try:
            import hashlib
            email_hash = hashlib.md5(email.lower().strip().encode()).hexdigest()
            resp = self.session.get(
                f"https://www.gravatar.com/{email_hash}.json",
                timeout=self.timeout
            )
            if resp.status_code == 200:
                data = resp.json()
                for entry in data.get("entry", []):
                    name = entry.get("displayName", "")
                    if name:
                        result.entities.append(ScanEntity(
                            entity_type="person",
                            value=name,
                            source="gravatar",
                            confidence="high",
                            metadata={"email": email, "profile_url": entry.get("profileUrl", "")}
                        ))
        except Exception:
            pass

    # ── Username Scanner ─────────────────────────────────────

    def _scan_username(self, username: str, result: ScanResult):
        """Check for username across platforms."""
        platforms = {
            "GitHub": f"https://api.github.com/users/{username}",
            "Twitter": f"https://twitter.com/{username}",
            "Reddit": f"https://www.reddit.com/user/{username}/about.json",
            "Instagram": f"https://www.instagram.com/{username}/",
            "LinkedIn": f"https://www.linkedin.com/in/{username}/",
        }

        for platform, url in platforms.items():
            try:
                resp = self.session.get(url, timeout=self.timeout)
                if resp.status_code == 200:
                    result.entities.append(ScanEntity(
                        entity_type="social",
                        value=f"{platform.lower()}:{username}",
                        source="username_enum",
                        confidence="medium",
                        metadata={
                            "platform": platform,
                            "url": url,
                            "status": resp.status_code,
                        }
                    ))

                    # Extract extra info from GitHub API
                    if platform == "GitHub" and resp.headers.get("Content-Type", "").startswith("application/json"):
                        gh_data = resp.json()
                        if gh_data.get("name"):
                            result.entities.append(ScanEntity(
                                entity_type="person",
                                value=gh_data["name"],
                                source="github_api",
                                confidence="high",
                                metadata={
                                    "username": username,
                                    "bio": gh_data.get("bio", ""),
                                    "location": gh_data.get("location", ""),
                                    "company": gh_data.get("company", ""),
                                    "blog": gh_data.get("blog", ""),
                                    "public_repos": gh_data.get("public_repos", 0),
                                }
                            ))
                        if gh_data.get("email"):
                            result.entities.append(ScanEntity(
                                entity_type="email",
                                value=gh_data["email"],
                                source="github_api",
                                confidence="high",
                                metadata={"username": username}
                            ))

            except requests.RequestException:
                continue
