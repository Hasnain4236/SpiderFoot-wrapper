'use client'
import { useEffect, useRef, useState } from 'react'

interface Props {
    report: string       // Full or partial report text (streamed or complete)
    isStreaming?: boolean
    model?: string
    tokens?: { total: number }
}

export default function TacticalReport({ report, isStreaming, model, tokens }: Props) {
    const endRef = useRef<HTMLDivElement>(null)
    const [copied, setCopied] = useState(false)

    // Auto-scroll logic
    const [shouldAutoScroll, setShouldAutoScroll] = useState(true)

    // Handle scroll events to toggle auto-scroll
    const handleScroll = (e: React.UIEvent<HTMLDivElement>) => {
        const { scrollTop, scrollHeight, clientHeight } = e.currentTarget
        // If user is near bottom (within 50px), enable auto-scroll. Otherwise disable.
        const atBottom = scrollHeight - scrollTop - clientHeight < 50
        setShouldAutoScroll(atBottom)
    }

    useEffect(() => {
        if (isStreaming && shouldAutoScroll) {
            endRef.current?.scrollIntoView({ behavior: 'smooth' })
        }
    }, [report, isStreaming, shouldAutoScroll])

    const handleCopy = () => {
        navigator.clipboard.writeText(report)
        setCopied(true)
        setTimeout(() => setCopied(false), 2000)
    }

    return (
        <div className="glass-card overflow-hidden">
            {/* Header */}
            <div className="flex items-center justify-between px-4 py-3 border-b" style={{ borderColor: 'var(--border-glass)' }}>
                <div className="flex items-center gap-2">
                    {/* Animated status dot */}
                    <span className={`w-2 h-2 rounded-full ${isStreaming ? 'bg-yellow-400 animate-pulse' : 'bg-green-400'}`} />
                    <span className="font-intel text-xs tracking-widest uppercase" style={{ color: 'var(--text-muted)' }}>
                        {isStreaming ? 'Streaming Analysis...' : '🛡️ Tactical Intelligence Report'}
                    </span>
                </div>
                <div className="flex items-center gap-3">
                    {model && (
                        <span className="font-intel text-xs" style={{ color: 'var(--text-muted)' }}>{model}</span>
                    )}
                    {tokens && (
                        <span className="font-intel text-xs" style={{ color: 'var(--text-muted)' }}>{tokens.total} tokens</span>
                    )}
                    {!isStreaming && report && (
                        <button onClick={handleCopy} className="btn-cyber text-xs px-3 py-1">
                            {copied ? 'Copied!' : 'Copy'}
                        </button>
                    )}
                </div>
            </div>

            {/* Report body */}
            <div
                className="p-5 overflow-y-auto report-content"
                style={{ maxHeight: '60vh', minHeight: '200px' }}
                onScroll={handleScroll}
            >
                {report ? (
                    <div style={{ whiteSpace: 'pre-wrap', lineHeight: 1.7 }}>
                        <ReportRenderer text={report} />
                        {isStreaming && (
                            <span className="inline-block w-2 h-4 ml-0.5 animate-pulse" style={{ background: '#00F2FF', verticalAlign: 'text-bottom' }} />
                        )}
                        <div ref={endRef} />
                    </div>
                ) : (
                    <div className="flex items-center justify-center h-40">
                        <p className="font-intel text-sm" style={{ color: 'var(--text-muted)' }}>
                            Awaiting intelligence data...
                        </p>
                    </div>
                )}
            </div>
        </div>
    )
}


/** Simple renderer that highlights markdown headings and emphasis */
function ReportRenderer({ text }: { text: string }) {
    const lines = text.split('\n')
    return (
        <>
            {lines.map((line, i) => {
                if (line.startsWith('## ')) return (
                    <h2 key={i} style={{ color: '#00F2FF', margin: '1.2rem 0 0.4rem', fontSize: '0.95rem', letterSpacing: '0.05em', textTransform: 'uppercase' }}>
                        {line.slice(3)}
                    </h2>
                )
                if (line.startsWith('### ')) return (
                    <h3 key={i} style={{ color: 'rgba(255,255,255,0.85)', margin: '0.8rem 0 0.3rem', fontSize: '0.875rem' }}>
                        {line.slice(4)}
                    </h3>
                )
                if (line.startsWith('- ') || line.startsWith('* ')) return (
                    <li key={i} style={{ color: 'rgba(255,255,255,0.7)', lineHeight: 1.6, fontSize: '0.875rem', marginLeft: '1.2rem' }}>
                        {renderInline(line.slice(2))}
                    </li>
                )
                if (line.trim() === '---') return <hr key={i} style={{ borderColor: 'rgba(255,255,255,0.08)', margin: '0.8rem 0' }} />
                if (line.trim() === '') return <div key={i} style={{ height: '0.4rem' }} />
                return (
                    <p key={i} style={{ color: 'rgba(255,255,255,0.75)', lineHeight: 1.7, fontSize: '0.875rem', marginBottom: '0.3rem' }}>
                        {renderInline(line)}
                    </p>
                )
            })}
        </>
    )
}

function renderInline(text: string): React.ReactNode {
    // Bold: **text**
    const parts = text.split(/(\*\*[^*]+\*\*)/g)
    return parts.map((part, i) => {
        if (part.startsWith('**') && part.endsWith('**')) {
            return <strong key={i} style={{ color: 'white' }}>{part.slice(2, -2)}</strong>
        }
        return <span key={i}>{part}</span>
    })
}
