#!/usr/bin/env bash
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 🛡️  AI-OSINT Graph Investigator — Full Stack Launcher
# Starts backend (FastAPI :8000) + frontend (Next.js :3000)
# Usage: bash run.sh
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"
FRONTEND_DIR="$SCRIPT_DIR/frontend"
PYTHON="$VENV_DIR/bin/python"
PIP="$VENV_DIR/bin/pip"
UVICORN="$VENV_DIR/bin/uvicorn"

BACKEND_PID=""
FRONTEND_PID=""

echo ""
echo "  🛡️  AI-OSINT Graph Investigator"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# ── Step 0: Kill anything on ports 8000/3000 ────────────────
echo "  🧹 Clearing ports..."
fuser -k 8000/tcp 2>/dev/null
fuser -k 3000/tcp 2>/dev/null
sleep 1

# ── Step 1: Ensure venv exists ─────────────────────────────
if [ ! -f "$PYTHON" ]; then
    echo "  📦 Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
    echo "  ✅ venv created"
else
    echo "  ✅ venv found"
fi

# ── Step 2: Install Python dependencies ────────────────────
echo "  📦 Syncing Python deps..."
"$PIP" install -q --upgrade pip 2>/dev/null
"$PIP" install -q \
    groq neo4j python-dotenv requests beautifulsoup4 bs4 \
    aiohttp pydantic rich fastapi "uvicorn[standard]" python-multipart \
    2>/dev/null
echo "  ✅ Python deps ready"

# ── Step 3: Frontend setup ──────────────────────────────────
FRONTEND_OK=false
if command -v node &>/dev/null && command -v npm &>/dev/null; then
    echo "  📦 Syncing frontend deps..."
    cd "$FRONTEND_DIR"
    rm -f package-lock.json
    npm install --legacy-peer-deps 2>/dev/null
    FRONTEND_OK=true
    echo "  ✅ Frontend deps ready"
    cd "$SCRIPT_DIR"
else
    echo "  ⚠️  Node.js not found — skipping frontend"
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  🚀 Starting services..."
echo "  Backend  → http://localhost:8000"
echo "  API Docs → http://localhost:8000/docs"
[ "$FRONTEND_OK" = true ] && echo "  Frontend → http://localhost:3000"
echo ""
echo "  Press Ctrl+C to stop all."
echo ""

# ── Step 4: Start SpiderFoot ────────────────────────────────
echo "🕷️  Starting SpiderFoot..."
if [ ! -d "spiderfoot" ]; then
    echo "❌ SpiderFoot not found! Cloning..."
    git clone --depth 1 https://github.com/smicallef/spiderfoot.git spiderfoot
fi

# Ensure dependencies are installed (silently)
"$PIP" install -q -r spiderfoot/requirements.txt 2>/dev/null

SF_PID=""
if ! curl -s http://127.0.0.1:5001 > /dev/null; then
    cd "$SCRIPT_DIR/spiderfoot"
    # Log to file instead of /dev/null for debugging
    "$PYTHON" sf.py -l 127.0.0.1:5001 > ../spiderfoot.log 2>&1 &
    SF_PID=$!
    cd "$SCRIPT_DIR"
    echo "  [SPIDERFOOT] Started (PID: $SF_PID)"
    
    # Wait for SpiderFoot to actually bind to the port
    echo "  ⏳ Waiting for SpiderFoot to initialize..."
    for i in {1..30}; do
        if curl -s http://127.0.0.1:5001 > /dev/null; then
            echo "  ✅ SpiderFoot is up!"
            break
        fi
        sleep 1
    done
else
    echo "  [SPIDERFOOT] Already running on :5001"
fi

# ── Cleanup: kill child PIDs on exit (runs once) ────────────
cleanup() {
    echo ""
    echo "  🛑 Shutting down..."
    [ -n "$BACKEND_PID" ]  && kill "$BACKEND_PID"  2>/dev/null
    [ -n "$FRONTEND_PID" ] && kill "$FRONTEND_PID" 2>/dev/null
    [ -n "$SF_PID" ]       && kill "$SF_PID"       2>/dev/null
    # Also kill any remaining processes on the ports
    fuser -k 8000/tcp 2>/dev/null
    fuser -k 3000/tcp 2>/dev/null
    fuser -k 5001/tcp 2>/dev/null
    echo "  ✅ Done."
    exit 0
}
trap cleanup SIGINT SIGTERM

# ── Step 5: Start Backend ───────────────────────────────────
cd "$SCRIPT_DIR"
"$UVICORN" backend.server:app \
    --host 0.0.0.0 \
    --port 8000 \
    --reload \
    --log-level info &
BACKEND_PID=$!
echo "  [BACKEND] Started (PID: $BACKEND_PID)"

sleep 2

# ── Step 6: Start Frontend ──────────────────────────────────
if [ "$FRONTEND_OK" = true ]; then
    cd "$FRONTEND_DIR"
    npx next dev --port 3000 &
    FRONTEND_PID=$!
    echo "  [FRONTEND] Started (PID: $FRONTEND_PID)"
    cd "$SCRIPT_DIR"
fi

# Wait for children
wait
