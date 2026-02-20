"""
🔍 OsintScanner — SpiderFoot CLI Integration
Falls back to WebIntelCollector if SpiderFoot is not installed.
"""

import json
import subprocess
import logging
from datetime import datetime, timezone
from dataclasses import dataclass, field
from typing import Optional

from config import settings

logger = logging.getLogger("osint.scout")


@dataclass
class ScanEntity:
    """A single entity discovered during a scan."""
    entity_type: str  # domain, ip, email, phone, person, org, url, hash
    value: str
    source: str
    confidence: str = "medium"  # low, medium, high
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "type": self.entity_type,
            "value": self.value,
            "source": self.source,
            "confidence": self.confidence,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
        }


@dataclass
class ScanResult:
    """Aggregated result of an OSINT scan."""
    target: str
    scan_type: str
    entities: list[ScanEntity] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    scanner_used: str = "unknown"
    status: str = "completed"
    errors: list[str] = field(default_factory=list)

    @property
    def entity_count(self) -> int:
        return len(self.entities)

    @property
    def high_confidence_entities(self) -> list[ScanEntity]:
        return [e for e in self.entities if e.confidence == "high"]

    def to_dict(self) -> dict:
        return {
            "target": self.target,
            "scan_type": self.scan_type,
            "scanner": self.scanner_used,
            "status": self.status,
            "timestamp": self.timestamp,
            "entity_count": self.entity_count,
            "high_confidence_count": len(self.high_confidence_entities),
            "entities": [e.to_dict() for e in self.entities],
            "errors": self.errors,
        }

    def summary(self) -> str:
        type_counts = {}
        for e in self.entities:
            type_counts[e.entity_type] = type_counts.get(e.entity_type, 0) + 1
        parts = [f"{v} {k}(s)" for k, v in sorted(type_counts.items(), key=lambda x: -x[1])]
        return f"[{self.scanner_used}] {self.target}: {', '.join(parts) if parts else 'No entities found'}"


class OsintScanner:
    """
    Main scanner — routes to SpiderFoot CLI or WebIntelCollector.
    """

    def __init__(self):
        self.spiderfoot_available = settings.SPIDERFOOT_AVAILABLE
        if self.spiderfoot_available:
            from .spiderfoot_client import SpiderFootClient
            self.sf_client = SpiderFootClient(settings.SPIDERFOOT_URL)
            logger.info(f"✅ SpiderFoot enabled — using API at {settings.SPIDERFOOT_URL}")
        else:
            logger.info("⚠️  SpiderFoot not configured — using web intel fallback")

    def scan(self, target: str, scan_type: str = "auto") -> ScanResult:
        """
        Run an OSINT scan on the target.
        scan_type: auto, domain, ip, email, username
        """
        if scan_type == "auto":
            scan_type = self._detect_type(target)

        logger.info(f"🔍 Scanning: {target} (type: {scan_type})")

        result = None

        # Try SpiderFoot first if available
        if self.spiderfoot_available:
            try:
                # Check if SF server is up
                import requests
                requests.get(settings.SPIDERFOOT_URL, timeout=2)
                result = self._scan_spiderfoot(target, scan_type)
            except Exception as e:
                logger.warning(f"⚠️  SpiderFoot API unreachable ({e}) — failing over to web intel")
        
        # Fallback to WebIntelCollector
        if result is None:
            from .web_intel import WebIntelCollector
            collector = WebIntelCollector()
            result = collector.collect(target, scan_type)

        # Enrich with news, Reddit, GDELT intelligence
        try:
            from .incident_intel import IncidentIntelCollector
            enricher = IncidentIntelCollector()
            enricher.enrich(target, result)
        except Exception as e:
            logger.warning(f"⚠️  Incident intel enrichment skipped: {e}")

        return result

    def _detect_type(self, target: str) -> str:
        """Auto-detect what kind of target this is."""
        import re
        if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", target):
            return "ip"
        elif "@" in target:
            return "email"
        elif "." in target:
            return "domain"
        else:
            return "username"

    def _scan_spiderfoot(self, target: str, scan_type: str) -> ScanResult:
        """Run SpiderFoot scan via API."""
        result = ScanResult(
            target=target,
            scan_type=scan_type,
            scanner_used="spiderfoot_api"
        )

        scan_name = f"OSINT_SCAN_{target}_{int(datetime.now(timezone.utc).timestamp())}"
        
        # Get modules for this scan type from config
        modules = settings.SF_MODULES.get(scan_type, [])
        if not modules and scan_type == "domain":
             modules = settings.SF_MODULES["domain"]

        logger.info(f"🚀 Starting SpiderFoot scan for {target} with {len(modules)} modules")
        
        scan_id = self.sf_client.start_scan(target, scan_name, modules)
        
        if not scan_id:
            result.errors.append("Failed to start SpiderFoot scan")
            result.status = "error"
            return result

        logger.info(f"⏳ SpiderFoot scan started (ID: {scan_id}). Polling for results...")

        # Poll for completion (max 5 minutes)
        import time
        max_retries = 60  # 60 * 5s = 5 mins
        for _ in range(max_retries):
            status = self.sf_client.get_scan_status(scan_id)
            if status in ["FINISHED", "ABORTED", "ERROR"]:
                break
            time.sleep(5)
        else:
            self.sf_client.stop_scan(scan_id)
            result.errors.append("SpiderFoot scan timed out")
            result.status = "timeout"
        
        # Fetch results
        sf_data = self.sf_client.get_scan_results(scan_id)
        
        import html
        for item in sf_data:
            # Data from scaneventresults format:
            # [0] lastseen
            # [1] type (e.g. DOMAIN_NAME)
            # [2] module
            # [3] source_data
            # [4] false_positive
            # [5] event_value (datafield)
            
            if isinstance(item, list) and len(item) > 5:
                 e_type_raw = item[1]
                 e_type = self.sf_client.map_event_type(e_type_raw)
                 e_value = html.unescape(str(item[5]))
                 e_module = str(item[2])
                 
                 e_conf = 100 # SpiderFoot API here doesn't return confidence directly in this array

                 # Skip internal SF events or root
                 if "ROOT" in e_type_raw or "SCAN_" in e_type_raw:
                     continue
                     
                 # Map confidence
                 conf_level = self._map_confidence(e_conf)

                 entity = ScanEntity(
                    entity_type=e_type,
                    value=e_value,
                    source=f"spiderfoot:{e_module}",
                    confidence=conf_level,
                    metadata={
                        "sf_type": e_type_raw, 
                        "module": e_module,
                        "confidence_score": e_conf,
                        "source_data": html.unescape(str(item[3]))
                    }
                 )
                 result.entities.append(entity)
                 
        logger.info(f"📊 SpiderFoot scan finished: {len(result.entities)} entities found")
        return result

    def _map_confidence(self, score: int) -> str:
        if score >= 80:
            return "high"
        elif score >= 50:
            return "medium"
        return "low"
