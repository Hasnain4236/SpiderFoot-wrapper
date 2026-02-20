# 🛡️ SpiderFoot Wrapper — AI-OSINT Graph Investigator

A full-stack OSINT (Open Source Intelligence) tool that wraps [SpiderFoot](https://github.com/smicallef/spiderfoot) with a modern web UI, Neo4j graph database, and AI-powered analysis via Groq.

## What It Does

- **Scans targets** (domains, IPs, emails, usernames) using SpiderFoot's 200+ OSINT modules
- **Visualizes connections** as an interactive force-directed graph on a Next.js dashboard
- **AI analysis** generates tactical intelligence reports using Groq (Llama 3.3 70B)
- **Stores entity graphs** in Neo4j for persistent relationship mapping
- **Enriches results** with GDELT global events and RSS news feeds (via integrated incident intelligence adapter)

## Architecture

```
┌─────────────────┐      ┌──────────────────┐      ┌─────────────┐
│   Next.js UI    │ ◄──► │  FastAPI Backend  │ ◄──► │  SpiderFoot │
│   (port 3000)   │  WS  │   (port 8000)    │      │ (port 5001) │
└─────────────────┘      └──────┬───────────┘      └─────────────┘
                                │
                    ┌───────────┼───────────┐
                    ▼           ▼           ▼
              ┌──────────┐ ┌────────┐ ┌─────────┐
              │  Neo4j   │ │  Groq  │ │  GDELT  │
              │  Graph   │ │  AI    │ │  + RSS  │
              └──────────┘ └────────┘ └─────────┘
```

## Project Structure

```
├── run.sh                 # One-command launcher (starts everything)
├── config.py              # Centralized settings
├── pipeline.py            # OSINT pipeline orchestrator (Scout → Map → Analyze)
├── scout/
│   ├── scanner.py         # Main scanner — routes to SpiderFoot or fallback
│   ├── spiderfoot_client.py  # SpiderFoot API client (handles redirects, polling)
│   ├── web_intel.py       # Fallback scanner (DNS, HTTP, SSL, scraping)
│   └── incident_intel.py  # GDELT + RSS news enrichment adapter
├── graph/
│   └── neo4j_manager.py   # Neo4j graph storage
├── analyst/
│   └── groq_analyst.py    # AI report generation via Groq
├── backend/
│   └── server.py          # FastAPI API + WebSocket endpoints
├── frontend/              # Next.js 14 dashboard
│   └── src/
│       ├── app/page.tsx           # Main dashboard (scan input, tabs)
│       └── components/osint/
│           └── IntelGraph.tsx     # Canvas-based force-directed graph
├── Dockerfile             # Container setup
└── docker-compose.yml     # Full stack compose
```

## Quick Start

### Prerequisites

- Python 3.10+
- Node.js 18+
- Neo4j (optional — works without it)
- A [Groq API key](https://console.groq.com/) for AI analysis

### Setup

```bash
# Clone
git clone https://github.com/Hasnain4236/SpiderFoot-wrapper.git
cd SpiderFoot-wrapper

# Configure
cp .env.example .env
# Edit .env and add your Groq API key

# Launch everything (SpiderFoot + Backend + Frontend)
bash run.sh
```

The launcher will:
1. Create a Python venv and install dependencies
2. Install frontend npm packages
3. Clone and start SpiderFoot on port 5001
4. Start the FastAPI backend on port 8000
5. Start the Next.js frontend on port 3000

Then open **http://localhost:3000** in your browser.

### Manual Setup

If you prefer to set things up manually:

```bash
# Python
python3 -m venv .venv && source .venv/bin/activate
pip install groq neo4j python-dotenv requests beautifulsoup4 aiohttp pydantic \
    rich fastapi "uvicorn[standard]" python-multipart feedparser loguru

# Frontend
cd frontend && npm install && cd ..

# SpiderFoot
git clone --depth 1 https://github.com/smicallef/spiderfoot.git
pip install -r spiderfoot/requirements.txt
python spiderfoot/sf.py -l 127.0.0.1:5001 &

# Run
uvicorn backend.server:app --host 0.0.0.0 --port 8000 --reload &
cd frontend && npm run dev
```

## How Scanning Works

1. **Target input** — Enter a domain, IP, email, or username in the UI
2. **SpiderFoot scan** — The backend starts a SpiderFoot scan with relevant modules
3. **Polling** — The scanner polls SpiderFoot's API for completion, handling 303 redirects
4. **Enrichment** — Results are enriched with GDELT events and RSS intelligence feeds
5. **Graph mapping** — Entities are stored in Neo4j as connected nodes
6. **AI report** — Groq generates a tactical intelligence summary from the entity data
7. **Visualization** — The frontend renders an interactive force-directed graph

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/health` | Health check |
| POST | `/api/scan` | Start a scan |
| WS | `/ws/scan` | WebSocket for real-time scan updates |
| GET | `/docs` | Swagger API documentation |

## Current Limitations

- SpiderFoot scans can be slow (5-15 minutes for full domain scans)
- News/Reddit enrichment requires the companion [OSINT Incident Analysis](https://github.com/Hasnain4236) project installed locally
- Neo4j graph persistence is optional — the tool works without it but doesn't save between sessions
- The AI analysis quality depends on the volume and variety of entities found

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `Groq_api_key` | Groq API key for AI analysis | Yes |
| `NEO4J_URI` | Neo4j connection URI | No (default: bolt://localhost:7687) |
| `NEO4J_USER` | Neo4j username | No (default: neo4j) |
| `NEO4J_PASSWORD` | Neo4j password | No (default: password) |

## License

MIT
