'use client'
import { useState, useCallback, useRef } from 'react'
import dynamic from 'next/dynamic'
import { createScanSocket, WsMessage, Entity } from '@/lib/api'
import ScannerStatus from '@/components/osint/ScannerStatus'
import TacticalReport from '@/components/osint/TacticalReport'
import { EntityList } from '@/components/osint/EntityCard'

// Dynamic import (uses canvas — no SSR)
const IntelGraph = dynamic(() => import('@/components/osint/IntelGraph'), { ssr: false })

type Phase = 'idle' | 'A' | 'B' | 'C' | 'done' | 'error'

interface GraphNode { type: string; value: string; connections?: number }
interface GraphEdge { source: string; target: string; relationship: string }

export default function DashboardPage() {
    const [target, setTarget] = useState('')
    const [scanType, setScanType] = useState('auto')
    const [mode, setMode] = useState('full')

    const [phase, setPhase] = useState<Phase>('idle')
    const [statusMsg, setStatusMsg] = useState('')
    const [entities, setEntities] = useState<Entity[]>([])
    const [nodes, setNodes] = useState<GraphNode[]>([])
    const [edges, setEdges] = useState<GraphEdge[]>([])
    const [hubs, setHubs] = useState<unknown[]>([])
    const [report, setReport] = useState('')
    const [isStreaming, setIsStreaming] = useState(false)
    const [elapsed, setElapsed] = useState<number>()
    const [entityCount, setEntityCount] = useState(0)

    // Active tab for bottom section
    const [activeTab, setActiveTab] = useState<'report' | 'entities'>('report')

    const wsRef = useRef<WebSocket | null>(null)

    const handleMessage = useCallback((msg: WsMessage) => {
        switch (msg.type) {
            case 'status':
                setPhase(msg.phase as Phase)
                setStatusMsg(msg.message)
                break
            case 'entity':
                setEntities(prev => [...prev, msg.data])
                break
            case 'scan_complete':
                setEntityCount(msg.entity_count)
                break
            case 'graph':
                setNodes(msg.data.nodes as GraphNode[])
                setEdges(msg.data.edges as GraphEdge[])
                setHubs(msg.data.high_risk_hubs)
                break
            case 'analysis_chunk':
                setIsStreaming(true)
                setReport(prev => prev + msg.chunk)
                break
            case 'complete':
                setPhase('done')
                setIsStreaming(false)
                setElapsed(msg.elapsed)
                setStatusMsg(`✅ Complete in ${msg.elapsed}s`)
                break
            case 'error':
                setPhase('error')
                setStatusMsg(msg.message)
                setIsStreaming(false)
                break
        }
    }, [])

    const startScan = () => {
        if (!target.trim()) return
        setEntities([]); setNodes([]); setEdges([]); setHubs([])
        setReport(''); setStatusMsg('Connecting...'); setPhase('A')
        setIsStreaming(false); setElapsed(undefined); setEntityCount(0)

        if (wsRef.current) wsRef.current.close()
        wsRef.current = createScanSocket(target.trim(), scanType, mode, handleMessage, () => {
            setPhase('error')
            setStatusMsg('Connection failed — is the backend running?')
        })
    }

    const stopScan = () => {
        wsRef.current?.close()
        setPhase('idle')
        setStatusMsg('Scan stopped')
        setIsStreaming(false)
    }

    const isRunning = phase !== 'idle' && phase !== 'done' && phase !== 'error'

    return (
        <div className="min-h-screen flex flex-col">
            {/* ── Navbar ─────────────────────────────────────────── */}
            <nav className="border-b flex items-center justify-between px-6 h-14 shrink-0"
                style={{ borderColor: 'var(--border-glass)', background: 'rgba(11,14,20,0.9)', backdropFilter: 'blur(12px)' }}>
                <div className="flex items-center gap-3">
                    <div className="w-6 h-6 rounded flex items-center justify-center"
                        style={{ background: 'linear-gradient(135deg,#00F2FF,#7000FF)' }}>
                        <span className="text-xs">🛡️</span>
                    </div>
                    <span className="font-intel text-sm font-bold tracking-widest uppercase text-glow-cyan"
                        style={{ color: '#00F2FF' }}>
                        AI-OSINT
                    </span>
                    <span className="font-intel text-xs" style={{ color: 'var(--text-muted)' }}>Graph Investigator</span>
                </div>
                <div className="flex items-center gap-4">
                    {nodes.length > 0 && (
                        <span className="font-intel text-xs" style={{ color: 'var(--text-muted)' }}>
                            {nodes.length} nodes · {edges.length} edges
                        </span>
                    )}
                    <div className="w-2 h-2 rounded-full"
                        style={{ background: isRunning ? '#FFA500' : phase === 'done' ? '#00FF88' : '#444' }} />
                </div>
            </nav>

            <div className="flex-1 p-4 space-y-4 max-w-[1600px] w-full mx-auto overflow-y-auto">
                {/* ── Scanner Input ─────────────────────────────────── */}
                <div className="glass-card p-4">
                    <div className="flex gap-3 flex-wrap">
                        <div className="flex-1 min-w-64">
                            <input
                                className="input-cyber"
                                placeholder="Target: domain, IP, email, or username..."
                                value={target}
                                onChange={e => setTarget(e.target.value)}
                                onKeyDown={e => e.key === 'Enter' && !isRunning && startScan()}
                                disabled={isRunning}
                            />
                        </div>
                        <select value={scanType} onChange={e => setScanType(e.target.value)}
                            className="input-cyber" style={{ width: 'auto', minWidth: '120px' }} disabled={isRunning}>
                            <option value="auto">Auto Detect</option>
                            <option value="domain">Domain</option>
                            <option value="ip">IP Address</option>
                            <option value="email">Email</option>
                            <option value="username">Username</option>
                        </select>
                        <select value={mode} onChange={e => setMode(e.target.value)}
                            className="input-cyber" style={{ width: 'auto', minWidth: '100px' }} disabled={isRunning}>
                            <option value="full">Full Analysis</option>
                            <option value="quick">Quick</option>
                        </select>
                        {isRunning ? (
                            <button onClick={stopScan} className="btn-cyber btn-threat px-6">⏹ Stop</button>
                        ) : (
                            <button onClick={startScan} className="btn-cyber px-6" disabled={!target.trim()}>
                                ⟩ SCAN
                            </button>
                        )}
                    </div>
                </div>

                {/* ── Scanner Status ─────────────────────────────────── */}
                {phase !== 'idle' && (
                    <ScannerStatus phase={phase} message={statusMsg} entityCount={entityCount} elapsed={elapsed} />
                )}

                {/* ── Top Row: Graph + Stats ────────────────────────── */}
                <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
                    {/* Intelligence Graph — 3 cols */}
                    <div className="lg:col-span-3" style={{ minHeight: '420px' }}>
                        <IntelGraph nodes={nodes} edges={edges} />
                    </div>

                    {/* Stats Sidebar — 1 col */}
                    <div className="space-y-4">
                        {/* Graph Stats */}
                        <div className="glass-card p-4">
                            <h3 className="font-intel text-xs tracking-widest uppercase mb-3"
                                style={{ color: 'var(--text-muted)' }}>Stats</h3>
                            <div className="grid grid-cols-2 gap-2">
                                {[
                                    { label: 'Nodes', value: nodes.length, color: '#00F2FF' },
                                    { label: 'Edges', value: edges.length, color: '#7000FF' },
                                    { label: 'Hubs', value: hubs.length, color: '#FF3E3E' },
                                    { label: 'Entities', value: entityCount, color: '#00FF88' },
                                ].map(s => (
                                    <div key={s.label} className="glass-card p-2.5 text-center">
                                        <div className="font-intel text-xl font-bold" style={{ color: s.color }}>{s.value}</div>
                                        <div className="font-intel text-[10px] mt-0.5" style={{ color: 'var(--text-muted)' }}>{s.label}</div>
                                    </div>
                                ))}
                            </div>
                        </div>

                        {/* Intelligence Hubs */}
                        <div className="glass-card flex flex-col" style={{ maxHeight: '260px' }}>
                            <div className="px-3 py-2.5 border-b flex items-center gap-2 shrink-0"
                                style={{ borderColor: 'var(--border-glass)' }}>
                                <span className="w-2 h-2 rounded-full" style={{ background: '#FF3E3E' }} />
                                <span className="font-intel text-xs tracking-widest uppercase"
                                    style={{ color: 'var(--text-muted)' }}>Hubs</span>
                            </div>
                            <div className="overflow-y-auto p-2 space-y-1.5 flex-1">
                                {hubs.length === 0 ? (
                                    <p className="text-center font-intel text-xs py-4"
                                        style={{ color: 'var(--text-muted)' }}>No hubs detected</p>
                                ) : (
                                    (hubs as Array<{ value: string; type: string; connections: number }>).map((hub, i) => (
                                        <div key={i} className="glass-card p-2 flex items-center justify-between">
                                            <div className="flex items-center gap-1.5 min-w-0">
                                                <span className={`badge badge-${hub.type}`}>{hub.type}</span>
                                                <span className="font-intel text-xs truncate" style={{ color: 'white' }}>
                                                    {hub.value}
                                                </span>
                                            </div>
                                            <span className="font-intel text-xs shrink-0"
                                                style={{ color: '#FF3E3E' }}>🔗{hub.connections}</span>
                                        </div>
                                    ))
                                )}
                            </div>
                        </div>
                    </div>
                </div>

                {/* ── Bottom Row: Report + Entities (tabbed) ────────── */}
                <div className="glass-card">
                    {/* Tab bar */}
                    <div className="flex border-b" style={{ borderColor: 'var(--border-glass)' }}>
                        {([
                            { id: 'report' as const, label: '🧠 Tactical Report', count: report.length > 0 ? 1 : 0 },
                            { id: 'entities' as const, label: '📡 Entities', count: entities.length },
                        ]).map(tab => (
                            <button
                                key={tab.id}
                                onClick={() => setActiveTab(tab.id)}
                                className="px-5 py-3 font-intel text-xs tracking-wider uppercase transition-all"
                                style={{
                                    color: activeTab === tab.id ? '#00F2FF' : 'var(--text-muted)',
                                    borderBottom: activeTab === tab.id ? '2px solid #00F2FF' : '2px solid transparent',
                                    background: activeTab === tab.id ? 'rgba(0,242,255,0.03)' : 'transparent',
                                }}
                            >
                                {tab.label}
                                {tab.count > 0 && (
                                    <span className="ml-2 font-intel text-xs" style={{ color: '#00F2FF' }}>
                                        {tab.count}
                                    </span>
                                )}
                            </button>
                        ))}
                    </div>

                    {/* Tab content */}
                    <div style={{ maxHeight: '50vh', overflow: 'hidden' }}>
                        {activeTab === 'report' ? (
                            <TacticalReport report={report} isStreaming={isStreaming} />
                        ) : (
                            <div className="overflow-y-auto p-3 space-y-2" style={{ maxHeight: '50vh' }}>
                                {entities.length === 0 ? (
                                    <div className="flex items-center justify-center h-32">
                                        <p className="font-intel text-xs" style={{ color: 'var(--text-muted)' }}>
                                            No entities collected yet
                                        </p>
                                    </div>
                                ) : (
                                    <EntityList entities={entities} max={150} />
                                )}
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    )
}
