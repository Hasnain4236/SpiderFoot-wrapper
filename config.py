"""
🛡️ AI-OSINT Graph Investigator — Configuration
Centralized settings loaded from .env
"""

import os
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
load_dotenv(Path(__file__).parent / ".env")


class Settings:
    """Centralized configuration for the OSINT pipeline."""

    # ── Groq AI ──────────────────────────────────────────────
    GROQ_API_KEY: str = os.getenv("Groq_api_key", "")
    PRIMARY_MODEL: str = "llama-3.3-70b-versatile"
    FALLBACK_MODEL: str = "gemma2-9b-it"
    AI_TEMPERATURE: float = 0.2
    AI_MAX_TOKENS: int = 4096

    # ── Neo4j ────────────────────────────────────────────────
    NEO4J_URI: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    NEO4J_USER: str = os.getenv("NEO4J_USER", "neo4j")
    NEO4J_PASSWORD: str = os.getenv("NEO4J_PASSWORD", "password")

    # ── Pipeline ─────────────────────────────────────────────
    FRESHNESS_HOURS: int = 48  # Data older than this is stale
    MAX_SCAN_ENTITIES: int = 500
    HIGH_RISK_THRESHOLD: int = 5  # Min connections to flag as hub
    MAX_HUB_NODES: int = 20

    # ── SpiderFoot ───────────────────────────────────────────
    SPIDERFOOT_PATH: str = os.getenv("SPIDERFOOT_PATH", "spiderfoot")
    SPIDERFOOT_URL: str = "http://127.0.0.1:5001"
    SPIDERFOOT_AVAILABLE: bool = True  # We are forcing installation now

    # SpiderFoot Modules by Scan Type
    SF_MODULES = {
        "domain": [
            "sfp_dns", "sfp_whois", "sfp_crt", "sfp_subdomain",
            "sfp_hosting", "sfp_ip_neighbor", "sfp_shodan",
            "sfp_baderawholesalers", "sfp_botscout", "sfp_cleanbrowsing",
            "sfp_cloudflare", "sfp_crosstarget", "sfp_email",
            "sfp_google", "sfp_haveibeenpwned", "sfp_openphish",
            "sfp_phishtank", "sfp_quad9", "sfp_reputation",
            "sfp_spamhaus", "sfp_threatminer", "sfp_urlscan",
            "sfp_virustotal", "sfp_zoneh"
        ],
        "ip": [
            "sfp_asn", "sfp_ripe", "sfp_arin", "sfp_bgpview",
            "sfp_shodan", "sfp_virustotal", "sfp_threatminer",
            "sfp_spamhaus", "sfp_projecthoneypot", "sfp_onion",
            "sfp_malwarepatrol", "sfp_ipinfo"
        ],
        "email": [
            "sfp_haveibeenpwned", "sfp_emailrep", "sfp_gravatar",
            "sfp_hunter", "sfp_skymem", "sfp_snov", "sfp_twitter",
            "sfp_instagram", "sfp_github"
        ],
        "username": [
            "sfp_accounts", "sfp_github", "sfp_twitter",
            "sfp_instagram", "sfp_keybase", "sfp_venmo"
        ]
    }

    # ── Paths ────────────────────────────────────────────────
    PROJECT_ROOT: Path = Path(__file__).parent
    DATA_DIR: Path = PROJECT_ROOT / "data"
    LOGS_DIR: Path = PROJECT_ROOT / "logs"

    def __init__(self):
        # Ensure directories exist
        self.DATA_DIR.mkdir(exist_ok=True)
        self.LOGS_DIR.mkdir(exist_ok=True)

    def validate(self) -> dict:
        """Check which services are available."""
        status = {
            "groq_api": bool(self.GROQ_API_KEY),
            "neo4j": False,
            "spiderfoot": self.SPIDERFOOT_AVAILABLE,
        }

        # Quick Neo4j check
        try:
            from neo4j import GraphDatabase
            driver = GraphDatabase.driver(
                self.NEO4J_URI,
                auth=(self.NEO4J_USER, self.NEO4J_PASSWORD)
            )
            driver.verify_connectivity()
            driver.close()
            status["neo4j"] = True
        except Exception:
            status["neo4j"] = False

        return status

    def __repr__(self):
        return (
            f"Settings(\n"
            f"  groq_key={'✅ SET' if self.GROQ_API_KEY else '❌ MISSING'},\n"
            f"  model={self.PRIMARY_MODEL},\n"
            f"  neo4j={self.NEO4J_URI},\n"
            f"  spiderfoot={'✅' if self.SPIDERFOOT_AVAILABLE else '❌ Not found'},\n"
            f"  freshness={self.FRESHNESS_HOURS}h\n"
            f")"
        )


# Global settings instance
settings = Settings()
