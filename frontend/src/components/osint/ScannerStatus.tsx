'use client'

interface Props {
    phase: 'idle' | 'A' | 'B' | 'C' | 'done' | 'error'
    message?: string
    entityCount?: number
    elapsed?: number
}

const PHASES = [
    { id: 'A', label: 'SCOUT', icon: '🔍' },
    { id: 'B', label: 'MAP', icon: '🕸️' },
    { id: 'C', label: 'ANALYZE', icon: '🧠' },
]

export default function ScannerStatus({ phase, message, entityCount, elapsed }: Props) {
    const isActive = phase !== 'idle' && phase !== 'done' && phase !== 'error'

    return (
        <div className="glass-card p-4">
            {/* Phase Steps */}
            <div className="flex items-center gap-0 mb-4">
                {PHASES.map((p, idx) => {
                    const isCompleted = phase === 'done' || (phase !== 'idle' && PHASES.findIndex(x => x.id === phase) > idx)
                    const isCurrent = phase === p.id
                    return (
                        <div key={p.id} className="flex items-center flex-1">
                            <div className="flex items-center gap-2">
                                <div
                                    className={`w-8 h-8 rounded-full flex items-center justify-center text-sm transition-all duration-300
                    ${isCurrent ? 'border-2 glow-cyan animate-pulse ' : ''}
                    ${isCompleted ? 'border-2 ' : 'border '}
                  `}
                                    style={{
                                        borderColor: isCurrent ? '#00F2FF' : isCompleted ? '#00FF88' : 'rgba(255,255,255,0.15)',
                                        background: isCurrent ? 'rgba(0,242,255,0.1)' : isCompleted ? 'rgba(0,255,136,0.1)' : 'transparent',
                                    }}
                                >
                                    {isCompleted ? '✓' : p.icon}
                                </div>
                                <div>
                                    <div className="font-intel text-xs font-bold" style={{ color: isCurrent ? '#00F2FF' : isCompleted ? '#00FF88' : 'rgba(255,255,255,0.35)' }}>
                                        {p.label}
                                    </div>
                                </div>
                            </div>
                            {idx < PHASES.length - 1 && (
                                <div className="flex-1 mx-3 h-px" style={{ background: isCompleted ? 'rgba(0,255,136,0.3)' : 'rgba(255,255,255,0.08)' }} />
                            )}
                        </div>
                    )
                })}
            </div>

            {/* Status message */}
            <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                    {isActive && <span className="w-1.5 h-1.5 rounded-full bg-yellow-400 animate-pulse" />}
                    {phase === 'done' && <span className="w-1.5 h-1.5 rounded-full bg-green-400" />}
                    {phase === 'error' && <span className="w-1.5 h-1.5 rounded-full bg-red-400" />}
                    <span className="font-intel text-xs" style={{ color: 'var(--text-muted)' }}>
                        {message ||
                            (phase === 'idle' ? 'Ready to scan' :
                                phase === 'done' ? `✅ Complete in ${elapsed}s` :
                                    phase === 'error' ? '❌ Error occurred' : 'Processing...'
                            )
                        }
                    </span>
                </div>
                {entityCount !== undefined && entityCount > 0 && (
                    <span className="font-intel text-xs" style={{ color: '#00F2FF' }}>
                        {entityCount} entities
                    </span>
                )}
            </div>
        </div>
    )
}
