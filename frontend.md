To make your software look truly elite—like a 2026 intelligence console—you’ll use Shadcn UI for the component architecture and Tailwind CSS for that "Obsidian Glass" styling.

Below is your softwareskills.md, structured to serve as the blueprint for your "dashing" AI-OSINT platform.

🚀 AI-OSINT Investigator: Frontend & Logic Blueprint
🎨 Visual Identity & UI Stack
To achieve the "Damn, something is going on" look, we are moving away from generic dashboards toward High-Contrast Minimalist Glassmorphism.

1. The Core Stack
Framework: Next.js 15 (App Router)

Styling: Tailwind CSS + tailwindcss-animate

Components: Shadcn UI (Radix UI primitives)

Icons: Lucide-React (Thin/Light weight for a technical look)

2. Dashing Aesthetics (CSS Tricks)
Glassmorphism: Use backdrop-blur-md and bg-white/5 for cards. Add a subtle 1px border with border-white/10.

Typography: * Headings: Satoshi or Geist Sans (Clean, geometric).

Data/Stats: JetBrains Mono (The "Intelligence" font).

Color Palette:

Background: #0B0E14 (Deep Obsidian).

Primary Accent: #00F2FF (Cyber Cyan) or #7000FF (Electric Purple).

Alerts: #FF3E3E (High-threat Red).

🛠️ Software Skills & Feature Implementation
🛡️ Feature 1: The "Scout" Module (SpiderFoot CLI)
Skill: Python Integration & JSON Parsing.

Automate SpiderFoot via subprocess.

Analysis: Parse the output to filter for "High-Confidence" links only (e.g., leaked credentials, open S3 buckets).

🕸️ Feature 2: The "War Map" (Neo4j Visualization)
Skill: Graph Database Management & Cypher Querying.

Interactive Graph: Use neo4j-graph-viz or NeoDash to embed the graph directly into a Shadcn card.

Dashing Visuals: Set node colors by label (e.g., Domain = Purple, Person = Blue) and animate relationship lines.

🧠 Feature 3: The "Brain" (Groq + Llama-3 70B)
Skill: Prompt Engineering & LLM Inference Optimization.

Fastest Inference: Use the Groq Python SDK to hit sub-100ms response times.

Model Fallback: Implement a logic that switches from llama3-70b-8192 to mixtral-8x7b-32768 if rate limits occur.

Context Sifting: Programmatically strip out irrelevant SpiderFoot logs so the LLM only sees the "Intelligence Hubs."

🏗️ Folder Structure (Next.js + Shadcn)
Plaintext
/src
  /components
    /ui             <-- Shadcn raw components (Button, Card, Dialog)
    /osint
      - IntelligenceGraph.tsx   <-- Neo4j Visualization
      - TacticalReport.tsx     <-- Groq LLM Output
      - ScannerStatus.tsx      <-- SpiderFoot CLI progress
  /lib
    - groq-client.ts    <-- API logic for Llama-3
    - neo4j-driver.ts   <-- Connection to local graph db
  /app
    - dashboard/page.tsx <-- The "Bento Grid" layout
🚀 The Landing Page "Vibe"
To make the landing page look expensive, use the Aceternity UI "Beam" or "Spotlight" effect.

Hero Section: A blurred, moving background of Cypher queries drifting by.

CTA Button: A glass button with a border-cyan-500/50 that glows on hover.

Your Next Step:
Would you like the Tailwind CSS code for the GlassCard component so you can start pasting it into your Shadcn setup?

NeoDash: Build OSINT Dashboards Without Code

This video is helpful because it shows how to use NeoDash to create professional-looking, interactive dashboards directly on top of Neo4j, which is the "dashing" shortcut you need for your UI.