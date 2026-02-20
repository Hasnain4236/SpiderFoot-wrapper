/**
 * 🔌 API Client — communicates with the FastAPI backend
 */

const API = process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000'
const WS = process.env.NEXT_PUBLIC_WS_BASE || 'ws://localhost:8000'

// ── Types ────────────────────────────────────────────────────

export interface Entity {
    type: string
    value: string
    source: string
    confidence: 'high' | 'medium' | 'low'
    timestamp: string
    metadata: Record<string, unknown>
}

export interface ScanResult {
    target: string
    scan_type: string
    scanner: string
    status: string
    timestamp: string
    entity_count: number
    high_confidence_count: number
    entities: Entity[]
    errors: string[]
}

export interface GraphData {
    nodes: Array<{ type: string; value: string; connections?: number; metadata?: Record<string, unknown> }>
    edges: Array<{ source: string; target: string; relationship: string }>
    node_count: number
    edge_count: number
    stats?: Record<string, unknown>
}

export interface AnalysisResult {
    report: string
    model_used: string
    tokens: { prompt: number; completion: number; total: number }
    timestamp: string
    status: string
}

export interface ServiceStatus {
    groq_api: boolean
    neo4j: boolean
    spiderfoot: boolean
    graph_stats: Record<string, unknown>
    uptime_seconds: number
    version: string
}

// ── REST API ─────────────────────────────────────────────────

async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
    const res = await fetch(`${API}${path}`, {
        headers: { 'Content-Type': 'application/json' },
        ...options,
    })
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }))
        throw new Error(err.detail || `API error ${res.status}`)
    }
    return res.json()
}

export const api = {
    /** Check backend health and service status */
    status: () => apiFetch<ServiceStatus>('/api/status'),

    /** Run an OSINT scan on a target */
    scan: (target: string, scan_type = 'auto', mode = 'full') =>
        apiFetch<ScanResult>('/api/scan', {
            method: 'POST',
            body: JSON.stringify({ target, scan_type, mode }),
        }),

    /** Get entity relationship graph for a target */
    graph: (target: string) => apiFetch<GraphData>(`/api/graph/${encodeURIComponent(target)}`),

    /** Get high-risk intelligence hubs */
    hubs: (min_connections = 5) =>
        apiFetch<{ hubs: unknown[]; count: number }>(`/api/hubs?min_connections=${min_connections}`),

    /** Run AI analysis on intelligence data */
    analyze: (target: string, data: unknown, mode = 'full') =>
        apiFetch<AnalysisResult>('/api/analyze', {
            method: 'POST',
            body: JSON.stringify({ target, data, mode }),
        }),

    /** Stream AI analysis — returns async reader */
    analyzeStream: async (target: string, data: unknown, mode = 'full') => {
        const res = await fetch(`${API}/api/analyze/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ target, data, mode }),
        })
        return res.body?.getReader()
    },

    /** Full dashboard data for a target */
    dashboard: (target: string) =>
        apiFetch<{
            target: string; timestamp: string; entity_count: number;
            high_risk_count: number; graph: GraphData; recent_entities: Entity[]; status: string;
        }>(`/api/dashboard/${encodeURIComponent(target)}`),
}

// ── WebSocket ─────────────────────────────────────────────────

export type WsMessage =
    | { type: 'status'; phase: string; message: string }
    | { type: 'entity'; data: Entity }
    | { type: 'scan_complete'; entity_count: number; scanner: string }
    | { type: 'graph'; data: { nodes: unknown[]; edges: unknown[]; high_risk_hubs: unknown[] } }
    | { type: 'analysis_chunk'; chunk: string }
    | { type: 'complete'; elapsed: number }
    | { type: 'error'; message: string }

export function createScanSocket(
    target: string,
    scan_type: string,
    mode: string,
    onMessage: (msg: WsMessage) => void,
    onError?: (e: Event) => void,
): WebSocket {
    const ws = new WebSocket(`${WS}/ws/scan`)

    ws.onopen = () => {
        ws.send(JSON.stringify({ target, scan_type, mode }))
    }

    ws.onmessage = (event) => {
        try {
            const msg: WsMessage = JSON.parse(event.data)
            onMessage(msg)
        } catch {
            console.error('WS parse error:', event.data)
        }
    }

    ws.onerror = onError || ((e) => console.error('WS error:', e))

    return ws
}
