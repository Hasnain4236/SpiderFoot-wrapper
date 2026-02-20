"""
🧠 GroqAnalyst — AI-Powered Intelligence Analysis
Uses Llama-3 70B via Groq for tactical intelligence summaries.
Auto-fallback to Mixtral on rate limits. Supports streaming.
"""

import json
import logging
from typing import Generator, Optional
from datetime import datetime, timezone

from groq import Groq, RateLimitError, APIError

from config import settings

logger = logging.getLogger("osint.analyst")

# ── System Prompts ───────────────────────────────────────────

ANALYST_SYSTEM_PROMPT = """You are a Senior Military Intelligence Analyst with 20+ years of experience in OSINT, SIGINT, and HUMINT operations. You specialize in identifying hidden connections, threat patterns, and operational security failures.

Your analysis must follow this structure:

## 🎯 EXECUTIVE SUMMARY
A 2-3 sentence overview of the most critical findings.

## 🔴 HIGH-PRIORITY FINDINGS
Entities or connections that pose the highest risk or reveal the most intelligence value. Rank them.

## 🕸️ CONNECTION ANALYSIS
Identify hidden relationships between entities. Look for:
- Shared infrastructure (IPs, domains, hosting)
- Overlapping identities (emails, usernames, social profiles)
- Temporal patterns (when were entities created/modified)
- Geographical clustering

## ⚠️ THREAT ASSESSMENT
Rate the overall threat level (CRITICAL / HIGH / MEDIUM / LOW) with justification.

## 🎯 RECOMMENDED ACTIONS
Specific, actionable next steps for further investigation.

Rules:
- Be factual and precise. No speculation without evidence.
- Cite specific data points from the input.
- Use military/intelligence terminology where appropriate.
- Temperature is 0.2 — stay analytical, not creative.
- If the data is insufficient, state clearly what additional collection is needed."""


QUICK_ANALYSIS_PROMPT = """You are an intelligence analyst. Provide a BRIEF tactical assessment of these OSINT entities. Focus only on the most noteworthy findings. Keep it under 500 words."""


class GroqAnalyst:
    """
    AI analysis engine powered by Groq Cloud.
    Primary: Llama-3 70B | Fallback: Mixtral-8x7B
    """

    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError("❌ GROQ_API_KEY not set in .env")

        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.primary_model = settings.PRIMARY_MODEL
        self.fallback_model = settings.FALLBACK_MODEL
        self.temperature = settings.AI_TEMPERATURE
        self.max_tokens = settings.AI_MAX_TOKENS

        logger.info(f"✅ Groq Analyst initialized (primary: {self.primary_model})")

    def analyze(self, data: list | dict, mode: str = "full") -> dict:
        """
        Run AI analysis on intelligence data.
        
        Args:
            data: List of entities or dict of graph data
            mode: "full" for detailed report, "quick" for brief assessment
            
        Returns:
            dict with 'report', 'model_used', 'tokens', 'timestamp'
        """
        prompt = self._build_prompt(data, mode)
        system = ANALYST_SYSTEM_PROMPT if mode == "full" else QUICK_ANALYSIS_PROMPT

        # Try primary model first
        try:
            result = self._call_groq(system, prompt, self.primary_model)
            return result
        except RateLimitError:
            logger.warning(f"⚠️  Rate limit on {self.primary_model} — switching to {self.fallback_model}")
            try:
                result = self._call_groq(system, prompt, self.fallback_model)
                return result
            except Exception as e:
                logger.error(f"❌ Fallback model also failed: {e}")
                return self._error_response(str(e))
        except Exception as e:
            logger.error(f"❌ Analysis failed: {e}")
            return self._error_response(str(e))

    def analyze_stream(self, data: list | dict, mode: str = "full") -> Generator[str, None, None]:
        """
        Stream AI analysis — yields chunks of text as they arrive.
        Perfect for real-time display in the frontend.
        """
        prompt = self._build_prompt(data, mode)
        system = ANALYST_SYSTEM_PROMPT if mode == "full" else QUICK_ANALYSIS_PROMPT

        model = self.primary_model
        try:
            yield from self._stream_groq(system, prompt, model)
        except RateLimitError:
            logger.warning(f"⚠️  Rate limit — falling back to {self.fallback_model}")
            model = self.fallback_model
            yield f"\n\n⚠️ _Switched to {model} due to rate limits._\n\n"
            try:
                yield from self._stream_groq(system, prompt, model)
            except Exception as e:
                yield f"\n\n❌ Analysis failed: {str(e)}"

    def _build_prompt(self, data: list | dict, mode: str) -> str:
        """Convert raw intelligence data into a structured prompt for the LLM."""
        if isinstance(data, dict):
            # Graph data — extract key info
            pruned = self._prune_graph_data(data)
        elif isinstance(data, list):
            # Entity list — prune and format
            pruned = self._prune_entity_list(data)
        else:
            pruned = str(data)

        return f"""INTELLIGENCE INPUT:
The following automated OSINT scan data is provided for analysis. 
Structure your assessment based on the available data categories (Infrastructure, Identity, Threats).

{pruned}

Provide your analysis now."""

    def _prune_entity_list(self, entities: list) -> str:
        """Format simple entity list for LLM."""
        # Just use graph formatter if list is passed, treating it as flat nodes
        return self._prune_graph_data({"nodes": [{"type": e.entity_type, "value": e.value, "metadata": e.metadata, "confidence": e.confidence} if hasattr(e, "entity_type") else e for e in entities], "edges": []})

    def _prune_graph_data(self, graph_data: dict) -> str:
        """
        Organize graph data into structured intelligence sections.
        """
        nodes = graph_data.get("nodes", [])
        edges = graph_data.get("edges", [])
        
        # Categorize entities
        infra = []
        identity = []
        threats = []
        tech = []
        other = []
        
        for n in nodes:
            n_type = n.get("type", "unknown").lower()
            n_val = n.get("value", "")
            n_conf = n.get("confidence", "medium")
            n_meta = n.get("metadata", {})
            
            # Format: [TYPE] Value (Confidence) {Important Meta}
            # Extract key metadata for context
            meta_str = ""
            if "module" in n_meta: meta_str += f"src={n_meta['module']} "
            if "port" in n_meta: meta_str += f"port={n_meta['port']} "
            if "breach" in n_type or "leaked" in n_type: meta_str += "⚠️ BREACH "
            
            line = f"- [{n_type.upper()}] {n_val} ({n_conf}) {meta_str.strip()}"
            
            if n_type in ["ip", "domain", "dns", "asn", "geolocation", "service"]:
                infra.append(line)
            elif n_type in ["person", "email", "username", "social", "phone"]:
                identity.append(line)
            elif n_type in ["threat", "vulnerability", "malicious", "breach", "blacklist"]:
                threats.append(line)
            elif n_type in ["technology", "server", "software"]:
                tech.append(line)
            else:
                other.append(line)

        # Build Structured Output
        output = [f"GRAPH SUMMARY: {len(nodes)} nodes, {len(edges)} edges\n"]
        
        if threats:
            output.append("## 🚨 THREAT INDICATORS")
            output.extend(threats[:50])
            output.append("")
            
        if identity:
            output.append("## 👤 IDENTITY GRAPH")
            output.extend(identity[:50])
            output.append("")
            
        if infra:
            output.append("## 🌍 INFRASTRUCTURE MAP")
            output.extend(infra[:100])
            output.append("")
            
        if tech:
            output.append("## 💻 TECHNOLOGY STACK")
            output.extend(tech[:30])
            output.append("")

        if edges:
            output.append("## 🕸️ KEY RELATIONSHIPS")
            # Filter for interesting edges only
            count = 0
            for e in edges:
                if count > 50: break
                rel = e.get('relationship', 'RELATED')
                # skip generic HAS_... edges if we have too many
                if "HAS_" in rel and len(edges) > 50: continue
                output.append(f"  {e.get('source')} --[{rel}]--> {e.get('target')}")
                count += 1

        return "\n".join(output)

    def _call_groq(self, system: str, prompt: str, model: str) -> dict:
        """Make a non-streaming Groq API call."""
        completion = self.client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )

        return {
            "report": completion.choices[0].message.content,
            "model_used": model,
            "tokens": {
                "prompt": completion.usage.prompt_tokens,
                "completion": completion.usage.completion_tokens,
                "total": completion.usage.total_tokens,
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "success",
        }

    def _stream_groq(self, system: str, prompt: str, model: str) -> Generator[str, None, None]:
        """Make a streaming Groq API call."""
        stream = self.client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            stream=True,
        )

        for chunk in stream:
            delta = chunk.choices[0].delta
            if delta.content:
                yield delta.content

    def _error_response(self, error: str) -> dict:
        return {
            "report": f"❌ ANALYSIS FAILED\n\nError: {error}\n\nPlease check your Groq API key and try again.",
            "model_used": "none",
            "tokens": {"prompt": 0, "completion": 0, "total": 0},
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "error",
        }
