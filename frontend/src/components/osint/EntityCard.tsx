'use client'
import { Entity } from '@/lib/api'

const TYPE_LABELS: Record<string, string> = {
    ip: 'IP', domain: 'DOMAIN', email: 'EMAIL', social: 'SOCIAL',
    org: 'ORG', geolocation: 'GEO', service: 'SVC', technology: 'TECH',
    person: 'PERSON', url: 'URL', metadata: 'META', asn: 'ASN',
    target: 'TARGET', subdomain: 'SUB',
}

export function EntityCard({ entity }: { entity: Entity }) {
    const label = TYPE_LABELS[entity.type] || entity.type.toUpperCase()

    return (
        <div className="glass-card p-3 animate-fade-in flex items-start gap-3 group">
            <span className={`badge badge-${entity.type} mt-0.5 shrink-0`}>{label}</span>
            <div className="min-w-0 flex-1">
                <p className={`font-intel text-sm entity-${entity.type} truncate`}>{entity.value}</p>
                <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
                    {entity.source} · <span className={`badge badge-${entity.confidence}`}>{entity.confidence}</span>
                </p>
            </div>
        </div>
    )
}

export function EntityList({ entities, max = 50 }: { entities: Entity[]; max?: number }) {
    const shown = entities.slice(0, max)
    return (
        <div className="space-y-2">
            {shown.map((e, i) => (
                <EntityCard key={`${e.type}-${e.value}-${i}`} entity={e} />
            ))}
            {entities.length > max && (
                <p className="text-center text-xs font-intel" style={{ color: 'var(--text-muted)' }}>
                    +{entities.length - max} more entities
                </p>
            )}
        </div>
    )
}
