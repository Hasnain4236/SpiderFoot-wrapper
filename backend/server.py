"""
🚀 FastAPI Server — AI-OSINT Graph Investigator Backend
Exposes the pipeline as REST + WebSocket API.

Endpoints:
    GET  /api/status          — Service health check
    POST /api/scan            — Run OSINT scan
    GET  /api/graph/{target}  — Get entity graph
    POST /api/analyze         — Run AI analysis
    GET  /api/dashboard/{target} — Aggregated dashboard data
    WS   /ws/scan             — Real-time scan + analysis stream
"""

import json
import time
import logging
import asyncio
from datetime import datetime, timezone
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from config import settings
from scout.scanner import OsintScanner
from graph.neo4j_manager import Neo4jManager
from analyst.groq_analyst import GroqAnalyst
from backend.models import (
    ScanRequest, AnalyzeRequest,
    ScanResponse, GraphResponse, AnalysisResponse,
    DashboardResponse, StatusResponse, EntityOut
)

logger = logging.getLogger("osint.api")
START_TIME = time.time()

# ── App Initialization ───────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize shared resources on startup."""
    logger.info("🚀 AI-OSINT backend starting up...")
    app.state.scanner = OsintScanner()
    app.state.graph = Neo4jManager()
    app.state.analyst = GroqAnalyst()
    logger.info("✅ All pipeline modules initialized")
    yield
    # Shutdown
    app.state.graph.close()
    logger.info("🛑 Backend shut down cleanly")


app = FastAPI(
    title="AI-OSINT Graph Investigator API",
    description="Military-grade OSINT intelligence platform — Scout, Map, Analyze.",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS (allow Next.js frontend) ────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Helper ───────────────────────────────────────────────────

def _entity_to_out(entity) -> EntityOut:
    """Convert ScanEntity to API response model."""
    if hasattr(entity, 'entity_type'):
        return EntityOut(
            type=entity.entity_type,
            value=entity.value,
            source=entity.source,
            confidence=entity.confidence,
            timestamp=entity.timestamp,
            metadata=entity.metadata,
        )
    return EntityOut(**entity)


# ══════════════════════════════════════════════════════════════
# ENDPOINTS
# ══════════════════════════════════════════════════════════════

@app.get("/api/status", response_model=StatusResponse, tags=["Health"])
async def get_status():
    """Check which services are available and get graph stats."""
    svc_status = settings.validate()
    graph_stats = app.state.graph.get_stats()

    return StatusResponse(
        groq_api=svc_status.get("groq_api", False),
        neo4j=svc_status.get("neo4j", False),
        spiderfoot=svc_status.get("spiderfoot", False),
        graph_stats=graph_stats,
        uptime_seconds=round(time.time() - START_TIME, 1),
    )


@app.get("/api/v1/health", tags=["Health"])
async def health_check():
    """Alias for status check to satisfy frontend polling."""
    return await get_status()


@app.post("/api/scan", response_model=ScanResponse, tags=["Pipeline"])
async def run_scan(req: ScanRequest):
    """
    Run an OSINT scan on the target and load results into the graph.
    Returns all discovered entities.
    """
    try:
        # Run scan
        loop = asyncio.get_event_loop()
        scan_result = await loop.run_in_executor(
            None,
            lambda: app.state.scanner.scan(req.target, req.scan_type)
        )

        # Load into graph
        await loop.run_in_executor(
            None,
            lambda: app.state.graph.load_scan_data(scan_result)
        )

        return ScanResponse(
            target=scan_result.target,
            scan_type=scan_result.scan_type,
            scanner=scan_result.scanner_used,
            status=scan_result.status,
            timestamp=scan_result.timestamp,
            entity_count=scan_result.entity_count,
            high_confidence_count=len(scan_result.high_confidence_entities),
            entities=[_entity_to_out(e) for e in scan_result.entities],
            errors=scan_result.errors,
        )

    except Exception as e:
        logger.error(f"Scan error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/graph/{target}", response_model=GraphResponse, tags=["Graph"])
async def get_graph(target: str):
    """
    Get the entity relationship graph for a target.
    Returns nodes and edges for visualization.
    """
    try:
        loop = asyncio.get_event_loop()
        graph_data = await loop.run_in_executor(
            None,
            lambda: app.state.graph.get_entity_graph(target)
        )
        stats = app.state.graph.get_stats()

        return GraphResponse(
            nodes=graph_data.get("nodes", []),
            edges=graph_data.get("edges", []),
            node_count=graph_data.get("node_count", 0),
            edge_count=graph_data.get("edge_count", 0),
            stats=stats,
        )

    except Exception as e:
        logger.error(f"Graph error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/hubs", tags=["Graph"])
async def get_high_risk_hubs(min_connections: int = 5, limit: int = 20):
    """Get intelligence hubs — nodes with many connections."""
    try:
        loop = asyncio.get_event_loop()
        hubs = await loop.run_in_executor(
            None,
            lambda: app.state.graph.get_high_risk_nodes(min_connections, limit)
        )
        return {"hubs": hubs, "count": len(hubs)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/analyze", response_model=AnalysisResponse, tags=["AI"])
async def run_analysis(req: AnalyzeRequest):
    """
    Run AI analysis on provided intelligence data.
    Returns a full Tactical Intelligence Report.
    """
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: app.state.analyst.analyze(req.data, req.mode)
        )
        return AnalysisResponse(**result)

    except Exception as e:
        logger.error(f"Analysis error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/analyze/stream", tags=["AI"])
async def run_analysis_stream(req: AnalyzeRequest):
    """
    Stream AI analysis in real-time.
    Returns a streaming text response (Server-Sent Events compatible).
    """
    def generate():
        for chunk in app.state.analyst.analyze_stream(req.data, req.mode):
            yield chunk

    return StreamingResponse(
        generate(),
        media_type="text/plain",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@app.get("/api/dashboard/{target}", response_model=DashboardResponse, tags=["Dashboard"])
async def get_dashboard(target: str):
    """
    One-shot dashboard endpoint — scan + graph + top entities.
    Used by the frontend dashboard page.
    """
    try:
        loop = asyncio.get_event_loop()

        # Run a fresh quick scan
        scan_result = await loop.run_in_executor(
            None,
            lambda: app.state.scanner.scan(target)
        )
        await loop.run_in_executor(
            None,
            lambda: app.state.graph.load_scan_data(scan_result)
        )

        # Get graph
        graph_data = await loop.run_in_executor(
            None,
            lambda: app.state.graph.get_entity_graph(target)
        )
        high_risk = await loop.run_in_executor(
            None,
            lambda: app.state.graph.get_high_risk_nodes()
        )

        return DashboardResponse(
            target=target,
            timestamp=datetime.now(timezone.utc).isoformat(),
            entity_count=scan_result.entity_count,
            high_risk_count=len(high_risk),
            graph=GraphResponse(
                nodes=graph_data.get("nodes", []),
                edges=graph_data.get("edges", []),
                node_count=graph_data.get("node_count", 0),
                edge_count=graph_data.get("edge_count", 0),
            ),
            recent_entities=[
                _entity_to_out(e) for e in scan_result.high_confidence_entities[:20]
            ],
            status=scan_result.status,
        )

    except Exception as e:
        logger.error(f"Dashboard error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/graph/stale", tags=["Graph"])
async def clear_stale_data(hours: int = 48):
    """Remove graph data older than the given hours (default: 48h freshness cutoff)."""
    try:
        loop = asyncio.get_event_loop()
        deleted = await loop.run_in_executor(
            None,
            lambda: app.state.graph.clear_stale_data(hours)
        )
        return {"deleted_nodes": deleted, "freshness_hours": hours}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/export/pdf", tags=["Export"])
async def export_pdf(req: AnalyzeRequest):
    """
    Generate a Tactical Intelligence Report and return as downloadable PDF.
    Falls back to markdown text export if PDF generation fails.
    """
    import io
    import re as _re

    loop = asyncio.get_event_loop()

    # Run analysis first
    try:
        result = await loop.run_in_executor(
            None,
            lambda: app.state.analyst.analyze(req.data, req.mode)
        )
    except Exception as e:
        logger.error(f"Analysis error during export: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {e}")

    report_text = result.get("report", "No analysis available.")
    model_used = result.get("model_used", "unknown")
    timestamp = result.get("timestamp", datetime.now(timezone.utc).isoformat())

    def _ascii(text: str) -> str:
        """Convert to ASCII-safe string for PDF."""
        text = text.replace('`', "'")
        return ''.join(c if 32 <= ord(c) < 127 else '' for c in text)

    # Try PDF generation with fpdf2
    try:
        from fpdf import FPDF

        pdf = FPDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)

        # Title
        pdf.set_font("Helvetica", "B", 18)
        pdf.cell(190, 10, "TACTICAL INTELLIGENCE REPORT", ln=True, align="C")
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(190, 6, _ascii(f"Target: {req.target} | Model: {model_used} | {timestamp}"), ln=True, align="C")
        pdf.set_text_color(0, 0, 0)
        pdf.line(10, pdf.get_y() + 2, 200, pdf.get_y() + 2)
        pdf.ln(8)

        # Body — use cell() for each line to avoid multi_cell width bugs
        pdf.set_font("Helvetica", "", 10)
        for line in report_text.split("\n"):
            safe = _ascii(line.strip())
            if not safe:
                pdf.ln(4)
                continue

            # Truncate very long lines
            if len(safe) > 90:
                # Split long lines
                words = safe.split()
                current = ""
                for word in words:
                    if len(current) + len(word) + 1 > 90:
                        if safe.startswith("##") or safe.startswith("#"):
                            pdf.set_font("Helvetica", "B", 12)
                        else:
                            pdf.set_font("Helvetica", "", 10)
                        pdf.cell(190, 5, current.strip(), ln=True)
                        current = word + " "
                    else:
                        current += word + " "
                if current.strip():
                    pdf.set_font("Helvetica", "", 10)
                    pdf.cell(190, 5, current.strip(), ln=True)
            else:
                if safe.startswith("##"):
                    pdf.ln(3)
                    pdf.set_font("Helvetica", "B", 12)
                    pdf.cell(190, 6, safe.lstrip("# "), ln=True)
                    pdf.ln(1)
                elif safe.startswith("#"):
                    pdf.set_font("Helvetica", "B", 14)
                    pdf.cell(190, 7, safe.lstrip("# "), ln=True)
                    pdf.ln(1)
                elif safe.startswith("- "):
                    pdf.set_font("Helvetica", "", 10)
                    pdf.cell(190, 5, "  " + safe, ln=True)
                else:
                    pdf.set_font("Helvetica", "", 10)
                    pdf.cell(190, 5, safe, ln=True)

        # Footer
        pdf.ln(6)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.set_font("Helvetica", "I", 7)
        pdf.set_text_color(120, 120, 120)
        pdf.ln(3)
        pdf.cell(190, 4, "AI-OSINT Graph Investigator | Classification: UNCLASSIFIED", ln=True, align="C")

        buffer = io.BytesIO()
        pdf.output(buffer)
        buffer.seek(0)

        safe_target = _re.sub(r'[^a-zA-Z0-9_-]', '_', req.target)
        filename = f"osint_report_{safe_target}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M')}.pdf"

        return StreamingResponse(
            buffer,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    except Exception as pdf_err:
        logger.warning(f"PDF generation failed ({pdf_err}), falling back to markdown export")

        # Fallback: return as markdown text file
        md_content = f"""# TACTICAL INTELLIGENCE REPORT

**Target:** {req.target}
**Model:** {model_used}
**Generated:** {timestamp}

---

{report_text}

---
*AI-OSINT Graph Investigator | Classification: UNCLASSIFIED*
"""
        buffer = io.BytesIO(md_content.encode("utf-8"))
        safe_target = _re.sub(r'[^a-zA-Z0-9_-]', '_', req.target)
        filename = f"osint_report_{safe_target}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M')}.md"

        return StreamingResponse(
            buffer,
            media_type="text/markdown",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )


# ══════════════════════════════════════════════════════════════
# WEBSOCKET — Real-time pipeline stream
# ══════════════════════════════════════════════════════════════

@app.websocket("/ws/scan")
async def websocket_scan(websocket: WebSocket):
    """
    WebSocket endpoint for real-time scan + analysis streaming.

    Client sends:
        {"target": "example.com", "scan_type": "auto", "mode": "full"}

    Server streams back:
        {"type": "status", "message": "Scanning..."}
        {"type": "entity", "data": {...}}
        {"type": "graph", "data": {...}}
        {"type": "analysis_chunk", "chunk": "text..."}
        {"type": "complete", "elapsed": 12.3}
    """
    await websocket.accept()
    logger.info(f"🔌 WebSocket connected: {websocket.client}")

    try:
        # Get scan request from client
        raw = await websocket.receive_text()
        req_data = json.loads(raw)
        target = req_data.get("target", "")
        scan_type = req_data.get("scan_type", "auto")
        mode = req_data.get("mode", "full")

        if not target:
            await websocket.send_json({"type": "error", "message": "No target provided"})
            return

        start_time = time.time()

        # ── PHASE A: SCOUT ────────────────────────────────────
        await websocket.send_json({"type": "status", "phase": "A", "message": f"🔍 Scanning {target}..."})

        loop = asyncio.get_event_loop()
        scan_result = await loop.run_in_executor(
            None,
            lambda: app.state.scanner.scan(target, scan_type)
        )

        # Stream entities to client
        for entity in scan_result.entities:
            entity_data = entity.to_dict() if hasattr(entity, 'to_dict') else entity
            await websocket.send_json({"type": "entity", "data": entity_data})

        await websocket.send_json({
            "type": "scan_complete",
            "entity_count": scan_result.entity_count,
            "scanner": scan_result.scanner_used,
        })

        # ── PHASE B: WAR MAP ──────────────────────────────────
        await websocket.send_json({"type": "status", "phase": "B", "message": "🕸️ Building intelligence graph..."})

        await loop.run_in_executor(
            None,
            lambda: app.state.graph.load_scan_data(scan_result)
        )

        graph_data = await loop.run_in_executor(
            None,
            lambda: app.state.graph.get_entity_graph(target)
        )
        high_risk = await loop.run_in_executor(
            None,
            lambda: app.state.graph.get_high_risk_nodes()
        )

        await websocket.send_json({
            "type": "graph",
            "data": {
                "nodes": graph_data.get("nodes", []),
                "edges": graph_data.get("edges", []),
                "high_risk_hubs": high_risk,
            }
        })

        # ── PHASE C: BRAIN ────────────────────────────────────
        await websocket.send_json({"type": "status", "phase": "C", "message": "🧠 AI analyzing intelligence..."})

        intel = {
            "target": target,
            "nodes": graph_data.get("nodes", []),
            "edges": graph_data.get("edges", []),
            "high_risk_hubs": high_risk,
        }

        # Stream AI analysis chunks
        for chunk in app.state.analyst.analyze_stream(intel, mode):
            await websocket.send_json({"type": "analysis_chunk", "chunk": chunk})
            await asyncio.sleep(0)  # Yield control so chunks actually send

        elapsed = round(time.time() - start_time, 1)
        await websocket.send_json({"type": "complete", "elapsed": elapsed})
        logger.info(f"✅ WS scan complete for {target} in {elapsed}s")

    except WebSocketDisconnect:
        logger.info("🔌 WebSocket client disconnected")
    except json.JSONDecodeError:
        await websocket.send_json({"type": "error", "message": "Invalid JSON payload"})
    except Exception as e:
        logger.error(f"❌ WebSocket error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
