"""
🌐 IncidentIntelCollector — News, Reddit & GDELT Intelligence Enrichment

Wraps the Incident Analysis project's ingesters to provide richer OSINT data.
Converts RawDataItem → ScanEntity so the existing pipeline, Neo4j graph,
and frontend all benefit automatically.
"""

import sys
import os
import asyncio
import logging
import re
from datetime import datetime, timezone, timedelta
from typing import Optional

from scout.scanner import ScanEntity, ScanResult

logger = logging.getLogger("osint.incident_intel")

# ── Add the other project to Python path ──────────────────────
INCIDENT_TOOL_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "Osint_tool"
)
# Fallback: hardcoded path
if not os.path.isdir(INCIDENT_TOOL_PATH):
    INCIDENT_TOOL_PATH = "/home/syedhasnainnaqvi/Documents/Osint_tool"

if INCIDENT_TOOL_PATH not in sys.path:
    sys.path.insert(0, INCIDENT_TOOL_PATH)


def _safe_import_ingesters():
    """
    Import ingesters from the Incident Analysis project.
    
    We must temporarily manipulate sys.path and sys.modules because:
    - The other project imports `from config import get_settings`
    - Our project also has a `config.py` which shadows theirs
    - We swap path priority during import, then restore it
    """
    modules = {}

    # Save current state
    original_path = sys.path.copy()
    cached_config = sys.modules.pop("config", None)

    # Put the other project first so its `config/` package wins
    cwd = os.getcwd()
    try:
        sys.path = [p for p in sys.path if os.path.abspath(p) != os.path.abspath(cwd)]
        sys.path.insert(0, INCIDENT_TOOL_PATH)

        try:
            from src.ingestion.news import NewsIngester
            modules["news"] = NewsIngester
        except Exception as e:
            logger.warning(f"Could not import NewsIngester: {e}")

        try:
            from src.ingestion.reddit import RedditIngester
            modules["reddit"] = RedditIngester
        except Exception as e:
            logger.warning(f"Could not import RedditIngester: {e}")

        try:
            from src.ingestion.gdelt import GDELTIngester
            modules["gdelt"] = GDELTIngester
        except Exception as e:
            logger.warning(f"Could not import GDELTIngester: {e}")

        try:
            from src.ingestion.rss import RSSIngester
            modules["rss"] = RSSIngester
        except Exception as e:
            logger.warning(f"Could not import RSSIngester: {e}")

    finally:
        # Restore original path
        sys.path = original_path
        # Restore our config module if it was loaded before
        if cached_config is not None:
            sys.modules["config"] = cached_config

    return modules


def _safe_import_ner():
    """Attempt to import NER processor."""
    try:
        from src.processing.ner import NERExtractor
        return NERExtractor
    except Exception as e:
        logger.debug(f"NER not available: {e}")
        return None


class IncidentIntelCollector:
    """
    Enriches OSINT scan results with intelligence from news, social media,
    and global event databases.

    Uses the Incident Analysis project's ingesters under the hood, then
    converts the output into ScanEntity objects that fit the existing pipeline.
    """

    def __init__(self, max_results_per_source: int = 15, freshness_hours: int = 72):
        self.max_results = max_results_per_source
        self.freshness_hours = freshness_hours
        self._ingesters = _safe_import_ingesters()
        self._ner_cls = _safe_import_ner()
        logger.info(
            f"📰 IncidentIntelCollector ready — {len(self._ingesters)} sources: "
            f"{', '.join(self._ingesters.keys()) or 'none'}"
        )

    # ── Public API ────────────────────────────────────────────

    def enrich(self, target: str, result: ScanResult) -> None:
        """
        Enrich an existing ScanResult with news/social/GDELT intelligence.
        Runs the async ingesters synchronously and appends entities.
        """
        if not self._ingesters:
            logger.warning("No incident ingesters available — skipping enrichment")
            return

        try:
            # Build search keywords from the target
            keywords = self._target_to_keywords(target)
            logger.info(f"📰 Enriching scan for '{target}' with keywords: {keywords}")

            # Run async ingesters
            raw_items = self._run_ingesters(keywords)
            logger.info(f"📰 Collected {len(raw_items)} raw items from incident sources")

            # Convert to ScanEntities
            new_entities = self._convert_items(raw_items, target)

            # Optional: Run NER on the content to extract people, orgs, locations
            ner_entities = self._run_ner(raw_items)
            new_entities.extend(ner_entities)

            # Add to result
            result.entities.extend(new_entities)
            logger.info(
                f"📰 Added {len(new_entities)} enrichment entities "
                f"({len(ner_entities)} from NER)"
            )

        except Exception as e:
            logger.error(f"Enrichment failed: {e}")
            result.errors.append(f"Enrichment error: {e}")

    # ── Internals ─────────────────────────────────────────────

    def _target_to_keywords(self, target: str) -> list[str]:
        """Convert a scan target into useful search keywords."""
        keywords = [target]

        # For emails, also search the username and domain
        if "@" in target:
            parts = target.split("@")
            keywords.append(parts[0])  # username
            keywords.append(parts[1])  # domain

        # For domains, strip common prefixes
        if "." in target and "@" not in target:
            clean = target.replace("www.", "").replace("http://", "").replace("https://", "")
            if clean != target:
                keywords.append(clean)
            # Also search the org name (domain without TLD)
            org_name = clean.split(".")[0]
            if len(org_name) > 2:
                keywords.append(org_name)

        return keywords

    def _run_ingesters(self, keywords: list[str]) -> list:
        """Run all available ingesters and collect results."""
        from src.models import SearchQuery

        query = SearchQuery(
            keywords=keywords,
            start_date=datetime.utcnow() - timedelta(hours=self.freshness_hours),
            end_date=datetime.utcnow(),
            max_results=self.max_results,
        )

        all_items = []

        async def _gather():
            tasks = []
            instances = []

            for name, cls in self._ingesters.items():
                try:
                    instance = cls()
                    instances.append(instance)
                    tasks.append(instance.ingest(query))
                except Exception as e:
                    logger.error(f"Failed to instantiate {name}: {e}")

            if not tasks:
                return []

            results = await asyncio.gather(*tasks, return_exceptions=True)

            items = []
            for name, res in zip(self._ingesters.keys(), results):
                if isinstance(res, Exception):
                    logger.error(f"Ingester {name} failed: {res}")
                elif isinstance(res, list):
                    logger.info(f"  📰 {name}: {len(res)} items")
                    items.extend(res)

            # Clean up sessions
            for inst in instances:
                if hasattr(inst, 'close'):
                    try:
                        await inst.close()
                    except Exception:
                        pass

            return items

        # Run the async code
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # We're inside an existing event loop (e.g. FastAPI)
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    all_items = pool.submit(
                        lambda: asyncio.run(_gather())
                    ).result(timeout=60)
            else:
                all_items = asyncio.run(_gather())
        except Exception as e:
            logger.error(f"Async ingestion error: {e}")

        return all_items

    def _convert_items(self, raw_items: list, target: str) -> list[ScanEntity]:
        """Convert RawDataItem objects into ScanEntity objects."""
        entities = []

        for item in raw_items:
            source_type = getattr(item, 'source', 'unknown')
            source_name = source_type.value if hasattr(source_type, 'value') else str(source_type)

            # Determine entity type based on source
            entity_type = self._map_source_to_entity_type(source_name)

            # Build value from content
            content = getattr(item, 'raw_content', '')
            title = item.metadata.get('entry_title', '') or item.metadata.get('title', '')
            value = title if title else content[:200]

            # Skip empty items
            if not value or len(value.strip()) < 5:
                continue

            # Map confidence from metadata
            confidence = self._map_confidence(item)

            timestamp = item.timestamp.isoformat() if hasattr(item.timestamp, 'isoformat') else str(item.timestamp)

            entities.append(ScanEntity(
                entity_type=entity_type,
                value=value[:500],  # Truncate long content
                source=f"incident_intel:{source_name}",
                confidence=confidence,
                timestamp=timestamp,
                metadata={
                    "source_url": getattr(item, 'source_url', None),
                    "source_type": source_name,
                    "content_preview": content[:300] if content else "",
                    "feed_title": item.metadata.get('feed_title', ''),
                    "credibility_rating": item.metadata.get('credibility_rating', 'F'),
                    "platform": item.metadata.get('platform', source_name),
                }
            ))

        return entities

    def _run_ner(self, raw_items: list) -> list[ScanEntity]:
        """Run NER on collected items to extract people, orgs, locations."""
        if not self._ner_cls or not raw_items:
            return []

        entities = []
        try:
            ner = self._ner_cls()

            # Combine all content for NER
            all_text = []
            for item in raw_items[:20]:  # Limit to avoid slow processing
                content = getattr(item, 'raw_content', '')
                if content:
                    all_text.append(content)

            combined = "\n\n".join(all_text)

            # Extract named entities
            extracted = ner.extract(combined)
            seen = set()

            for ent_type, values in extracted.items():
                scan_type = self._map_ner_type(ent_type)
                for val in values:
                    val_clean = val.strip()
                    key = f"{scan_type}:{val_clean.lower()}"
                    if key in seen or len(val_clean) < 2:
                        continue
                    seen.add(key)

                    entities.append(ScanEntity(
                        entity_type=scan_type,
                        value=val_clean,
                        source="incident_intel:ner",
                        confidence="medium",
                        metadata={"ner_type": ent_type},
                    ))

        except Exception as e:
            logger.error(f"NER extraction failed: {e}")

        return entities

    # ── Mapping helpers ───────────────────────────────────────

    @staticmethod
    def _map_source_to_entity_type(source: str) -> str:
        """Map source type to entity type."""
        mapping = {
            "news": "news_article",
            "rss": "news_article",
            "social_media": "social_post",
            "gdelt": "global_event",
            "telegram": "social_post",
            "wayback": "archived_page",
        }
        return mapping.get(source, "intelligence")

    @staticmethod
    def _map_ner_type(ner_type: str) -> str:
        """Map NER entity type to scan entity type."""
        mapping = {
            "PERSON": "person",
            "PER": "person",
            "ORG": "org",
            "GPE": "geolocation",
            "LOC": "geolocation",
            "NORP": "org",
            "FAC": "service",
            "EVENT": "metadata",
        }
        return mapping.get(ner_type, "metadata")

    @staticmethod
    def _map_confidence(item) -> str:
        """Map credibility rating to confidence level."""
        cred = item.metadata.get('credibility_rating', 'F')
        if cred in ('A', 'B'):
            return "high"
        elif cred in ('C', 'D'):
            return "medium"
        return "low"
