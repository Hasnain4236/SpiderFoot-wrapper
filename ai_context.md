# 🧠 AI Context — AI-OSINT Graph Investigator

> **Last Updated:** 2026-02-20
> **Status:** ✅ All 3 Phases Built
> **Author Context:** Antigravity AI Agent (Gemini)

---

## 🎯 Project Vision

**Military-grade OSINT intelligence platform** using a "Scout, Map, Analyze" pipeline. Automates intelligence gathering, maps entity relationships in a graph database, and uses frontier LLMs for real-time tactical analysis. The UI looks like a **2026 intelligence console** — Obsidian Glass dark theme.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    AI-OSINT Platform                         │
├──────────┬──────────────────┬────────────────────────────────┤
│  SCOUT   │    WAR MAP       │         BRAIN (ANALYST)        │
│SpiderFoot│  Neo4j + Bloom   │  Groq Cloud (Llama-3 / Mixtral)│
│  (CLI)   │  Graph DB        │  Fast Inference (~300 tok/s)   │
├──────────┴──────────────────┴────────────────────────────────┤
│              Python 3.x Glue Pipeline (pipeline.py)          │
├──────────────────────────────────────────────────────────────┤
│           FastAPI Backend (backend/server.py) :8000          │
├──────────────────────────────────────────────────────────────┤
│         Next.js 15 + Tailwind CSS Frontend :3000             │
│         (Obsidian Glass Bento Grid Dashboard)                │
└──────────────────────────────────────────────────────────────┘
```

---

## � Project Structure

```
osint_tool/
├── .env                        ← API keys (Groq, Neo4j)
├── requirements.txt            ← Python dependencies
├── config.py                   ← Centralized settings
├── pipeline.py                 ← CLI orchestrator (Scout→Map→Analyze)
├── start.sh                    ← Start backend server
│
├── scout/
│   ├── scanner.py              ← SpiderFoot CLI wrapper + auto-detect type
│   └── web_intel.py            ← Standalone web fallback (DNS, HTTP, SSL, scrape)
│
├── graph/
│   └── neo4j_manager.py        ← Neo4j + in-memory graph fallback
│
├── analyst/
│   └── groq_analyst.py         ← Groq AI (Llama-3 70B, streaming, model fallback)
│
├── backend/
│   ├── models.py               ← Pydantic request/response schemas
│   └── server.py               ← FastAPI server (REST + WebSocket)
│
├── frontend/
│   ├── package.json            ← Next.js 15 deps
│   ├── tailwind.config.js      ← Obsidian Glass design tokens
│   ├── next.config.js          ← Points to backend API
│   └── src/
│       ├── app/
│       │   ├── globals.css     ← Full design system CSS
│       │   ├── layout.tsx      ← Root layout (fonts, bg effects)
│       │   └── page.tsx        ← Main dashboard (Bento Grid)
│       ├── components/osint/
│       │   ├── EntityCard.tsx  ← Entity display with type badges
│       │   ├── TacticalReport.tsx ← Streaming AI report
│       │   └── ScannerStatus.tsx  ← Phase progress bar
│       └── lib/
│           └── api.ts          ← TypeScript API client + WebSocket factory
│
├── data/                       ← Auto-generated scan reports (JSON + MD)
└── logs/                       ← Pipeline logs
```

---

## � Tech Stack

| Layer          | Technology                              |
|----------------|----------------------------------------|
| Collection     | SpiderFoot 4.0 (Web API) + WebIntel fallback |
| Graph DB       | Neo4j 5 (Primary) + In-memory fallback   |
| AI Engine      | Groq Cloud (Llama-3 70B → Mixtral fallback) |
| Glue           | Python 3.12, venv                      |
| Backend API    | FastAPI + Uvicorn                      |
| Frontend       | Next.js 15, TypeScript                 |
| UI             | Tailwind CSS, custom CSS (no Shadcn)   |
| Icons          | Lucide React                           |

---

## ⚙️ Environment Variables (.env)

```
Groq_api_key=gsk_...           ← Already configured ✅
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password
SPIDERFOOT_URL=http://127.0.0.1:5001
```

---

## 🚀 How to Run

### Full Stack (Recommended):
```bash
./run.sh
# Starts:
# 1. SpiderFoot (:5001)
# 2. Neo4j (Docker)
# 3. Backend (:8000)
# 4. Frontend (:3000)
```

### Manual Components:
```bash
# Backend
source venv/bin/activate
uvicorn backend.server:app --reload

# SpiderFoot
cd spiderfoot
../venv/bin/python3 sf.py -l 127.0.0.1:5001
```

---

## 🔑 API Endpoints

| Method | Endpoint                | What it does                          |
|--------|------------------------|---------------------------------------|
| GET    | `/api/status`          | Service health check                  |
| POST   | `/api/scan`            | Run OSINT scan (triggers SpiderFoot)  |
| GET    | `/api/graph/{target}`  | Get multi-hop entity graph            |
| GET    | `/api/hubs`            | Get high-risk intelligence hubs       |
| POST   | `/api/analyze`         | Run AI analysis (blocking)            |
| POST   | `/api/analyze/stream`  | Stream AI analysis (SSE)              |
| GET    | `/api/dashboard/{target}` | Full dashboard data (scan+graph) |
| POST   | `/api/export/pdf`      | Export PDF tactical report            |

---

## ⚡ Key Design Decisions

1. **SpiderFoot Integration** — Uses local REST API (:5001) for scans. Maps 18+ event types to strict entities.
2. **Neo4j First** — Stores full metadata as JSON strings. Queries are multi-hop (Target → Entity → Entity).
3. **Enriched LLM Context** — structured prompt with Infrastructure, Identity, and Threat sections.
4. **Resilience** — Fallbacks at every layer:
   - SpiderFoot down? → `web_intel.py`
   - Neo4j down? → In-memory graph
   - Llama-3 rate limit? → Mixtral

---

## 📋 Development Roadmap

- [x] Phase 1: Python pipeline (Scout + Graph + Analyst + CLI)
- [x] Phase 2: FastAPI backend (REST + WebSocket)
- [x] Phase 3: Next.js frontend (Bento Grid dashboard)
- [ ] Add Neo4j graph visualization (D3.js or Cytoscape embedded)
- [ ] Add authentication layer
- [ ] Add export to PDF report
- [ ] Deploy with Docker Compose
- [ ] Add historical scan tracking
- [ ] Mobile responsive polish

---

## 🧩 Previous Conversation Context

### Real-Time OSINT Enhancement (2026-02-13)
- Focused on real-time intelligence, 48h cutoff, 2-day news, daily Reddit/web searches
- Auto-refresh dashboard, data freshness indicators

### Setting Up Clawbot (2026-02-13)
- OpenClaw + Ollama + Qwen 2.5 for coding assistance

---

## 🧠 AI Agent Notes

- **When resuming**: Read this file first, all context is here
- **venv is at**: `osint_tool/venv/` — always use `venv/bin/python3` not system python
- **All imports verified ✅**: groq, neo4j, dotenv, requests, bs4, rich, fastapi, uvicorn
- **Next priorities**: Neo4j graph viz (D3.js), Docker Compose, PDF export
