import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
    title: 'AI-OSINT | Intelligence Console',
    description: 'Military-grade OSINT intelligence platform — Scout, Map, Analyze.',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
    return (
        <html lang="en">
            <head>
                <link rel="preconnect" href="https://fonts.googleapis.com" />
                <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
                <link
                    href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;700&family=Inter:wght@300;400;500;600;700&display=swap"
                    rel="stylesheet"
                />
            </head>
            <body className="bg-grid min-h-screen">
                {/* Top scan-line animation */}
                <div className="fixed top-0 left-0 right-0 h-px z-50" style={{ background: 'linear-gradient(90deg, transparent, #00F2FF40, transparent)' }} />

                {/* Radial glow in the center background */}
                <div
                    className="fixed inset-0 pointer-events-none"
                    style={{ background: 'radial-gradient(ellipse 60% 40% at 50% 0%, rgba(0,242,255,0.06) 0%, transparent 70%)' }}
                />

                {children}
            </body>
        </html>
    )
}
