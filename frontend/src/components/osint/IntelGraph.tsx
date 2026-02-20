'use client'
import { useRef, useEffect, useState, useCallback } from 'react'

// ── Types ────────────────────────────────────────────────────
interface GraphNode {
    type: string
    value: string
    connections?: number
    // Physics simulation properties
    x: number
    y: number
    vx: number
    vy: number
    radius: number
}

interface GraphEdge {
    source: string
    target: string
    relationship: string
}

interface Props {
    nodes: Array<{ type: string; value: string; connections?: number }>
    edges: Array<{ source: string; target: string; relationship: string }>
}

// ── Entity colors ─────────────────────────────────────────────
const TYPE_COLORS: Record<string, string> = {
    target: '#00F2FF',
    ip: '#4488FF',
    domain: '#9944FF',
    email: '#FF6E6E',
    social: '#00E0CC',
    org: '#FFA500',
    geolocation: '#00FF88',
    service: '#FF9500',
    technology: '#CF9FFF',
    person: '#FFD700',
    url: '#87CEEB',
    metadata: '#666666',
    asn: '#44AAFF',
    subdomain: '#BB77FF',
}

const NODE_LABEL: Record<string, string> = {
    target: 'TGT', ip: 'IP', domain: 'DOM', email: 'EML', social: 'SOC',
    org: 'ORG', geolocation: 'GEO', service: 'SVC', technology: 'TECH',
    person: 'USR', url: 'URL', metadata: 'META', asn: 'ASN', subdomain: 'SUB',
}

function getColor(type: string): string {
    return TYPE_COLORS[type] || '#555555'
}

function getLabel(type: string): string {
    return NODE_LABEL[type] || type.substring(0, 3).toUpperCase()
}

// ── Force-directed layout simulation ──────────────────────────
function simulate(
    nodes: GraphNode[],
    edges: GraphEdge[],
    width: number,
    height: number,
): void {
    const centerX = width / 2
    const centerY = height / 2

    // Build index for fast lookup
    const nodeMap = new Map<string, GraphNode>()
    for (const n of nodes) {
        nodeMap.set(`${n.type}:${n.value}`, n)
    }

    // Repulsion (nodes push each other apart)
    for (let i = 0; i < nodes.length; i++) {
        for (let j = i + 1; j < nodes.length; j++) {
            const a = nodes[i]
            const b = nodes[j]
            let dx = b.x - a.x
            let dy = b.y - a.y
            let dist = Math.sqrt(dx * dx + dy * dy) || 1
            const force = 800 / (dist * dist)
            const fx = (dx / dist) * force
            const fy = (dy / dist) * force
            a.vx -= fx
            a.vy -= fy
            b.vx += fx
            b.vy += fy
        }
    }

    // Attraction (edges pull connected nodes together)
    for (const edge of edges) {
        const a = nodeMap.get(edge.source)
        const b = nodeMap.get(edge.target)
        if (!a || !b) continue
        let dx = b.x - a.x
        let dy = b.y - a.y
        let dist = Math.sqrt(dx * dx + dy * dy) || 1
        const force = (dist - 100) * 0.02
        const fx = (dx / dist) * force
        const fy = (dy / dist) * force
        a.vx += fx
        a.vy += fy
        b.vx -= fx
        b.vy -= fy
    }

    // Centering force
    for (const n of nodes) {
        n.vx += (centerX - n.x) * 0.002
        n.vy += (centerY - n.y) * 0.002
    }

    // Apply velocities with damping
    for (const n of nodes) {
        n.vx *= 0.85
        n.vy *= 0.85
        n.x += n.vx
        n.y += n.vy
        // Boundary clamp
        n.x = Math.max(n.radius + 10, Math.min(width - n.radius - 10, n.x))
        n.y = Math.max(n.radius + 10, Math.min(height - n.radius - 10, n.y))
    }
}

// ── Main Component ────────────────────────────────────────────
export default function IntelGraph({ nodes: rawNodes, edges: rawEdges }: Props) {
    const canvasRef = useRef<HTMLCanvasElement>(null)
    const containerRef = useRef<HTMLDivElement>(null)
    const animRef = useRef<number>(0)

    const [dimensions, setDimensions] = useState({ width: 800, height: 500 })
    const [hoveredNode, setHoveredNode] = useState<GraphNode | null>(null)
    const [mousePos, setMousePos] = useState({ x: 0, y: 0 })

    // Internal graph state
    const graphRef = useRef<{ nodes: GraphNode[]; edges: GraphEdge[] }>({
        nodes: [],
        edges: [],
    })

    // Drag state
    const dragRef = useRef<{ node: GraphNode | null; active: boolean }>({
        node: null,
        active: false,
    })

    // Initialize nodes with physics properties
    useEffect(() => {
        if (rawNodes.length === 0) return

        // OPTIMIZATION: Cap visualization nodes for performance
        // The user wants "full spiderfoot" analysis (>500 nodes) but webgl/canvas 
        // physics gets slow with >200 nodes on JS force layout. 
        // We slice the most important ones (Target + high degree nodes usually come first or we just take first N)
        const VIS_LIMIT = 200
        const displayNodes = rawNodes.slice(0, VIS_LIMIT)

        // Filter edges to only those connecting displayNodes
        const nodeIds = new Set(displayNodes.map(n => n.value))
        const displayEdges = rawEdges.filter(e => nodeIds.has(e.source) && nodeIds.has(e.target))

        const { width, height } = dimensions
        const cx = width / 2
        const cy = height / 2

        const graphNodes: GraphNode[] = displayNodes.map((n, i) => {
            const angle = (i / displayNodes.length) * Math.PI * 2
            const r = Math.min(width, height) * 0.3
            const conns = n.connections || 1
            return {
                ...n,
                x: cx + Math.cos(angle) * r + (Math.random() - 0.5) * 40,
                y: cy + Math.sin(angle) * r + (Math.random() - 0.5) * 40,
                vx: 0,
                vy: 0,
                radius: Math.min(24, 8 + conns * 3),
            }
        })

        graphRef.current = { nodes: graphNodes, edges: rawEdges }
    }, [rawNodes, rawEdges, dimensions])

    // Resize observer
    useEffect(() => {
        const container = containerRef.current
        if (!container) return

        const observer = new ResizeObserver((entries) => {
            const { width, height } = entries[0].contentRect
            setDimensions({ width: Math.floor(width), height: Math.floor(Math.max(400, height)) })
        })
        observer.observe(container)
        return () => observer.disconnect()
    }, [])

    // Canvas rendering loop
    useEffect(() => {
        const canvas = canvasRef.current
        if (!canvas) return

        const ctx = canvas.getContext('2d')
        if (!ctx) return

        let running = true

        function render() {
            if (!running || !ctx) return
            const { nodes, edges } = graphRef.current
            const { width, height } = dimensions

            // Run simulation step
            if (nodes.length > 0 && !dragRef.current.active) {
                simulate(nodes, edges, width, height)
            }

            // Clear
            ctx.clearRect(0, 0, width, height)

            // Build lookup
            const nodeMap = new Map<string, GraphNode>()
            for (const n of nodes) nodeMap.set(`${n.type}:${n.value}`, n)

            // Draw edges
            for (const edge of edges) {
                const a = nodeMap.get(edge.source)
                const b = nodeMap.get(edge.target)
                if (!a || !b) continue

                ctx.beginPath()
                ctx.moveTo(a.x, a.y)
                ctx.lineTo(b.x, b.y)
                ctx.strokeStyle = 'rgba(0, 242, 255, 0.12)'
                ctx.lineWidth = 1
                ctx.stroke()

                // Edge label at midpoint
                const mx = (a.x + b.x) / 2
                const my = (a.y + b.y) / 2
                ctx.fillStyle = 'rgba(255, 255, 255, 0.15)'
                ctx.font = '8px "JetBrains Mono", monospace'
                ctx.textAlign = 'center'
                ctx.fillText(edge.relationship.replace('HAS_', ''), mx, my - 3)
            }

            // Draw nodes
            for (const node of nodes) {
                const color = getColor(node.type)
                const isHovered = hoveredNode === node

                // Glow
                if (isHovered || (node.connections && node.connections >= 3)) {
                    ctx.beginPath()
                    ctx.arc(node.x, node.y, node.radius + 6, 0, Math.PI * 2)
                    const grad = ctx.createRadialGradient(node.x, node.y, node.radius, node.x, node.y, node.radius + 8)
                    grad.addColorStop(0, color + '40')
                    grad.addColorStop(1, 'transparent')
                    ctx.fillStyle = grad
                    ctx.fill()
                }

                // Node circle
                ctx.beginPath()
                ctx.arc(node.x, node.y, node.radius, 0, Math.PI * 2)
                ctx.fillStyle = color + '25'
                ctx.fill()
                ctx.strokeStyle = isHovered ? color : color + '80'
                ctx.lineWidth = isHovered ? 2 : 1
                ctx.stroke()

                // Type label inside node
                ctx.fillStyle = color
                ctx.font = `bold ${Math.max(8, node.radius * 0.7)}px "JetBrains Mono", monospace`
                ctx.textAlign = 'center'
                ctx.textBaseline = 'middle'
                ctx.fillText(getLabel(node.type), node.x, node.y)

                // Value label below node
                ctx.fillStyle = 'rgba(255, 255, 255, 0.6)'
                ctx.font = '9px "JetBrains Mono", monospace'
                ctx.textBaseline = 'top'
                const label = node.value.length > 20 ? node.value.substring(0, 18) + '...' : node.value
                ctx.fillText(label, node.x, node.y + node.radius + 4)
            }

            animRef.current = requestAnimationFrame(render)
        }

        render()

        return () => {
            running = false
            cancelAnimationFrame(animRef.current)
        }
    }, [dimensions, hoveredNode])

    // Mouse interaction
    const findNode = useCallback((x: number, y: number): GraphNode | null => {
        const { nodes } = graphRef.current
        for (let i = nodes.length - 1; i >= 0; i--) {
            const n = nodes[i]
            const dx = x - n.x
            const dy = y - n.y
            if (dx * dx + dy * dy <= (n.radius + 4) * (n.radius + 4)) return n
        }
        return null
    }, [])

    const handleMouseMove = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
        const rect = canvasRef.current?.getBoundingClientRect()
        if (!rect) return
        const x = e.clientX - rect.left
        const y = e.clientY - rect.top
        setMousePos({ x, y })

        if (dragRef.current.active && dragRef.current.node) {
            dragRef.current.node.x = x
            dragRef.current.node.y = y
            dragRef.current.node.vx = 0
            dragRef.current.node.vy = 0
            return
        }

        const node = findNode(x, y)
        setHoveredNode(node)
        if (canvasRef.current) {
            canvasRef.current.style.cursor = node ? 'grab' : 'default'
        }
    }, [findNode])

    const handleMouseDown = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
        const rect = canvasRef.current?.getBoundingClientRect()
        if (!rect) return
        const node = findNode(e.clientX - rect.left, e.clientY - rect.top)
        if (node) {
            dragRef.current = { node, active: true }
            if (canvasRef.current) canvasRef.current.style.cursor = 'grabbing'
        }
    }, [findNode])

    const handleMouseUp = useCallback(() => {
        dragRef.current = { node: null, active: false }
        if (canvasRef.current) canvasRef.current.style.cursor = 'default'
    }, [])

    if (rawNodes.length === 0) {
        return (
            <div className="glass-card flex items-center justify-center" style={{ minHeight: '400px' }}>
                <div className="text-center">
                    <div className="text-3xl mb-3">🕸️</div>
                    <p className="font-intel text-sm" style={{ color: 'var(--text-muted)' }}>
                        Intelligence graph will appear here after scanning
                    </p>
                </div>
            </div>
        )
    }

    return (
        <div ref={containerRef} className="glass-card overflow-hidden relative" style={{ minHeight: '400px' }}>
            {/* Header */}
            <div className="absolute top-0 left-0 right-0 px-4 py-2 z-10 flex items-center justify-between"
                style={{ background: 'rgba(11,14,20,0.85)', borderBottom: '1px solid var(--border-glass)' }}>
                <div className="flex items-center gap-2">
                    <span className="w-2 h-2 rounded-full" style={{ background: '#00F2FF' }} />
                    <span className="font-intel text-xs tracking-widest uppercase" style={{ color: 'var(--text-muted)' }}>
                        Intelligence Graph
                    </span>
                </div>
                <span className="font-intel text-xs" style={{ color: 'var(--text-muted)' }}>
                    {rawNodes.length} nodes · {rawEdges.length} edges
                </span>
            </div>

            {/* Canvas */}
            <canvas
                ref={canvasRef}
                width={dimensions.width}
                height={dimensions.height}
                onMouseMove={handleMouseMove}
                onMouseDown={handleMouseDown}
                onMouseUp={handleMouseUp}
                onMouseLeave={handleMouseUp}
                style={{ display: 'block', width: '100%', height: '100%' }}
            />

            {/* Tooltip */}
            {hoveredNode && !dragRef.current.active && (
                <div
                    className="absolute z-20 glass-card p-3 pointer-events-none animate-fade-in"
                    style={{
                        left: Math.min(mousePos.x + 12, dimensions.width - 220),
                        top: Math.min(mousePos.y + 12, dimensions.height - 80),
                        minWidth: '180px',
                        background: 'rgba(11, 14, 20, 0.95)',
                        border: `1px solid ${getColor(hoveredNode.type)}40`,
                    }}
                >
                    <div className="flex items-center gap-2 mb-1">
                        <span className={`badge badge-${hoveredNode.type}`}>{hoveredNode.type.toUpperCase()}</span>
                    </div>
                    <p className="font-intel text-xs break-all" style={{ color: 'white' }}>
                        {hoveredNode.value}
                    </p>
                    {hoveredNode.connections !== undefined && hoveredNode.connections > 0 && (
                        <p className="font-intel text-xs mt-1" style={{ color: '#00F2FF' }}>
                            🔗 {hoveredNode.connections} connections
                        </p>
                    )}
                </div>
            )}

            {/* Legend */}
            <div className="absolute bottom-2 left-3 right-3 flex flex-wrap gap-2 z-10">
                {Object.entries(TYPE_COLORS)
                    .filter(([type]) => rawNodes.some(n => n.type === type))
                    .map(([type, color]) => (
                        <div key={type} className="flex items-center gap-1">
                            <span className="w-2 h-2 rounded-full" style={{ background: color }} />
                            <span className="font-intel text-[9px] uppercase" style={{ color: 'rgba(255,255,255,0.4)' }}>
                                {type}
                            </span>
                        </div>
                    ))}
            </div>
        </div>
    )
}
