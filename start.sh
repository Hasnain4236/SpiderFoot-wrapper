#!/usr/bin/env bash
# 🚀 Start the AI-OSINT backend server
# Usage: ./start.sh [--dev] [--port 8000]

set -e

PORT=${PORT:-8000}
DEV=${1:-""}

echo "🛡️  AI-OSINT Graph Investigator — Backend"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Port: $PORT"

# Activate venv
if [ -d "venv" ]; then
    source venv/bin/activate
    echo "  venv: ✅ activated"
else
    echo "  venv: ❌ Not found — run: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
    exit 1
fi

echo ""
if [ "$DEV" = "--dev" ]; then
    echo "  Mode: DEVELOPMENT (auto-reload)"
    uvicorn backend.server:app --host 0.0.0.0 --port $PORT --reload --log-level info
else
    echo "  Mode: PRODUCTION"
    uvicorn backend.server:app --host 0.0.0.0 --port $PORT --workers 2 --log-level info
fi
