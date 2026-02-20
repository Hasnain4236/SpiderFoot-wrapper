"""
📦 Pydantic Models — Request/Response schemas for the API
"""

from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime


# ── Request Models ───────────────────────────────────────────

class ScanRequest(BaseModel):
    target: str = Field(..., description="Target to scan (domain, IP, email, username)")
    scan_type: Literal["auto", "domain", "ip", "email", "username"] = "auto"
    mode: Literal["full", "quick"] = "full"


class AnalyzeRequest(BaseModel):
    target: str
    data: dict | list
    mode: Literal["full", "quick"] = "full"


# ── Response Models ──────────────────────────────────────────

class EntityOut(BaseModel):
    type: str
    value: str
    source: str
    confidence: str
    timestamp: str
    metadata: dict = {}


class ScanResponse(BaseModel):
    target: str
    scan_type: str
    scanner: str
    status: str
    timestamp: str
    entity_count: int
    high_confidence_count: int
    entities: list[EntityOut]
    errors: list[str] = []


class GraphResponse(BaseModel):
    nodes: list[dict]
    edges: list[dict]
    node_count: int
    edge_count: int
    stats: dict = {}


class AnalysisResponse(BaseModel):
    report: str
    model_used: str
    tokens: dict
    timestamp: str
    status: str


class DashboardResponse(BaseModel):
    target: str
    timestamp: str
    entity_count: int
    high_risk_count: int
    graph: GraphResponse
    recent_entities: list[EntityOut]
    status: str


class StatusResponse(BaseModel):
    groq_api: bool
    neo4j: bool
    spiderfoot: bool
    graph_stats: dict
    uptime_seconds: float
    version: str = "1.0.0"


class ErrorResponse(BaseModel):
    error: str
    detail: str = ""
