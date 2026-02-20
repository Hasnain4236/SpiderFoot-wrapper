#!/usr/bin/env python3
"""
🛡️ AI-OSINT Graph Investigator — Pipeline Orchestrator
Scout → Map → Analyze

Usage:
    python pipeline.py <target> [--type auto|domain|ip|email|username] [--mode full|quick] [--stream]

Examples:
    python pipeline.py example.com
    python pipeline.py 8.8.8.8 --type ip
    python pipeline.py user@email.com --type email --mode quick
    python pipeline.py johndoe --type username --stream
"""

import sys
import json
import logging
import argparse
from datetime import datetime, timezone
from pathlib import Path

# Rich console for beautiful terminal output
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.live import Live
from rich.markdown import Markdown
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

from config import settings
from scout.scanner import OsintScanner
from graph.neo4j_manager import Neo4jManager
from analyst.groq_analyst import GroqAnalyst

# ── Logging Setup ────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(name)s │ %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(settings.LOGS_DIR / "pipeline.log", mode="a"),
    ]
)
logger = logging.getLogger("osint.pipeline")
console = Console()


class OsintPipeline:
    """
    The main controller — orchestrates the Scout → Map → Analyze flow.
    """

    def __init__(self):
        self.scanner = OsintScanner()
        self.graph = Neo4jManager()
        self.analyst = GroqAnalyst()

    def run(self, target: str, scan_type: str = "auto", mode: str = "full", stream: bool = False) -> dict:
        """
        Execute the full OSINT pipeline.
        
        Args:
            target: The target to investigate (domain, IP, email, username)
            scan_type: Type of scan (auto, domain, ip, email, username)
            mode: Analysis mode (full, quick)
            stream: Whether to stream the AI analysis output
            
        Returns:
            Complete pipeline result dict
        """
        start_time = datetime.now(timezone.utc)

        self._print_header(target, scan_type)

        result = {
            "target": target,
            "scan_type": scan_type,
            "mode": mode,
            "timestamp": start_time.isoformat(),
            "phases": {},
        }

        # ══════════════════════════════════════════════════════
        # PHASE A: THE SCOUT
        # ══════════════════════════════════════════════════════
        console.print("\n[bold cyan]⟨ PHASE A ⟩ THE SCOUT[/bold cyan]")
        console.print("─" * 50)

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("🔍 Scanning target...", total=None)
            scan_result = self.scanner.scan(target, scan_type)
            progress.update(task, description="✅ Scan complete")

        # Print scan summary
        self._print_scan_summary(scan_result)
        result["phases"]["scout"] = {
            "entity_count": scan_result.entity_count,
            "high_confidence": len(scan_result.high_confidence_entities),
            "scanner": scan_result.scanner_used,
            "status": scan_result.status,
        }

        if scan_result.entity_count == 0:
            console.print("[yellow]⚠️  No entities found. Analysis skipped.[/yellow]")
            result["status"] = "no_data"
            return result

        # ══════════════════════════════════════════════════════
        # PHASE B: THE WAR MAP
        # ══════════════════════════════════════════════════════
        console.print("\n[bold magenta]⟨ PHASE B ⟩ THE WAR MAP[/bold magenta]")
        console.print("─" * 50)

        graph_stats = self.graph.load_scan_data(scan_result)
        high_risk = self.graph.get_high_risk_nodes()
        entity_graph = self.graph.get_entity_graph(target)

        self._print_graph_summary(graph_stats, high_risk)
        result["phases"]["graph"] = {
            "stats": graph_stats,
            "high_risk_hubs": len(high_risk),
            "subgraph": {
                "nodes": entity_graph.get("node_count", 0),
                "edges": entity_graph.get("edge_count", 0),
            }
        }

        # ══════════════════════════════════════════════════════
        # PHASE C: THE BRAIN
        # ══════════════════════════════════════════════════════
        console.print("\n[bold red]⟨ PHASE C ⟩ THE BRAIN[/bold red]")
        console.print("─" * 50)

        # Prepare intelligence data for the analyst
        intel_data = {
            "target": target,
            "scan_type": scan_type,
            "nodes": entity_graph.get("nodes", []),
            "edges": entity_graph.get("edges", []),
            "high_risk_hubs": high_risk,
        }

        if stream:
            report_text = self._run_streaming_analysis(intel_data, mode)
        else:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task("🧠 AI analyzing intelligence...", total=None)
                analysis = self.analyst.analyze(intel_data, mode)
                progress.update(task, description="✅ Analysis complete")

            report_text = analysis["report"]
            console.print(Panel(
                Markdown(report_text),
                title="[bold]🛡️ TACTICAL INTELLIGENCE REPORT[/bold]",
                border_style="red",
                padding=(1, 2),
            ))

            result["phases"]["analyst"] = {
                "model": analysis.get("model_used", "unknown"),
                "tokens": analysis.get("tokens", {}),
                "status": analysis.get("status", "unknown"),
            }

        # ══════════════════════════════════════════════════════
        # SAVE RESULTS
        # ══════════════════════════════════════════════════════
        elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()
        result["elapsed_seconds"] = elapsed
        result["status"] = "completed"

        # Save to data directory
        output_file = settings.DATA_DIR / f"report_{target.replace('.', '_')}_{int(start_time.timestamp())}.json"
        with open(output_file, "w") as f:
            json.dump(result, f, indent=2, default=str)

        # Save report markdown
        report_file = settings.DATA_DIR / f"report_{target.replace('.', '_')}_{int(start_time.timestamp())}.md"
        with open(report_file, "w") as f:
            f.write(f"# 🛡️ Intelligence Report: {target}\n")
            f.write(f"**Date:** {start_time.strftime('%Y-%m-%d %H:%M UTC')}\n")
            f.write(f"**Scan Type:** {scan_type}\n")
            f.write(f"**Entities Found:** {scan_result.entity_count}\n")
            f.write(f"**High-Risk Hubs:** {len(high_risk)}\n\n")
            f.write("---\n\n")
            f.write(report_text)

        self._print_footer(elapsed, output_file, report_file)

        return result

    def _run_streaming_analysis(self, intel_data: dict, mode: str) -> str:
        """Stream the AI analysis in real-time."""
        console.print("[dim]Streaming analysis from Groq...[/dim]\n")
        full_text = []

        console.print("┌─ [bold red]🛡️ TACTICAL INTELLIGENCE REPORT[/bold red] ─" + "─" * 30)
        for chunk in self.analyst.analyze_stream(intel_data, mode):
            console.print(chunk, end="")
            full_text.append(chunk)
        console.print("\n└" + "─" * 60)

        return "".join(full_text)

    # ── Pretty Printing ──────────────────────────────────────

    def _print_header(self, target: str, scan_type: str):
        status = settings.validate()
        status_str = " | ".join([
            f"Groq: {'✅' if status['groq_api'] else '❌'}",
            f"Neo4j: {'✅' if status['neo4j'] else '⚠️ in-memory'}",
            f"SpiderFoot: {'✅' if status['spiderfoot'] else '⚠️ web-intel'}",
        ])

        console.print(Panel(
            f"[bold white]TARGET:[/bold white] [cyan]{target}[/cyan]\n"
            f"[bold white]TYPE:[/bold white] [yellow]{scan_type}[/yellow]\n"
            f"[bold white]SERVICES:[/bold white] {status_str}",
            title="[bold red]🛡️ AI-OSINT GRAPH INVESTIGATOR[/bold red]",
            border_style="bright_red",
            padding=(1, 2),
        ))

    def _print_scan_summary(self, scan_result):
        table = Table(title="Scan Results", show_header=True, header_style="bold cyan")
        table.add_column("Type", style="yellow")
        table.add_column("Count", justify="right", style="white")
        table.add_column("Sample", style="dim")

        type_counts = {}
        type_samples = {}
        for e in scan_result.entities:
            t = e.entity_type
            type_counts[t] = type_counts.get(t, 0) + 1
            if t not in type_samples:
                type_samples[t] = e.value[:50]

        for t, count in sorted(type_counts.items(), key=lambda x: -x[1]):
            table.add_row(t.upper(), str(count), type_samples.get(t, ""))

        console.print(table)

        if scan_result.errors:
            for err in scan_result.errors:
                console.print(f"  [yellow]⚠️  {err}[/yellow]")

    def _print_graph_summary(self, stats: dict, high_risk: list):
        backend = stats.get("backend", "unknown")
        console.print(f"  Graph Backend: [cyan]{backend}[/cyan]")
        console.print(f"  Loaded: [green]{stats.get('loaded_this_scan', 0)}[/green] entities")

        if high_risk:
            console.print(f"\n  [bold yellow]🔗 Intelligence Hubs ({len(high_risk)}):[/bold yellow]")
            for node in high_risk[:10]:
                value = node.get("value", "unknown")
                connections = node.get("connections", 0)
                n_type = node.get("type", "")
                console.print(f"    [{n_type.upper()}] {value} — [red]{connections} connections[/red]")

    def _print_footer(self, elapsed: float, json_file: Path, md_file: Path):
        console.print(Panel(
            f"⏱️  Completed in [cyan]{elapsed:.1f}s[/cyan]\n"
            f"📄 JSON: [dim]{json_file}[/dim]\n"
            f"📝 Report: [dim]{md_file}[/dim]",
            title="[bold green]✅ PIPELINE COMPLETE[/bold green]",
            border_style="green",
            padding=(1, 2),
        ))

    def close(self):
        self.graph.close()


def main():
    parser = argparse.ArgumentParser(
        description="🛡️ AI-OSINT Graph Investigator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python pipeline.py example.com
  python pipeline.py 8.8.8.8 --type ip
  python pipeline.py user@email.com --type email --mode quick
  python pipeline.py johndoe --type username --stream
        """
    )
    parser.add_argument("target", help="Target to investigate (domain, IP, email, or username)")
    parser.add_argument("--type", dest="scan_type", default="auto",
                        choices=["auto", "domain", "ip", "email", "username"],
                        help="Type of scan (default: auto-detect)")
    parser.add_argument("--mode", default="full", choices=["full", "quick"],
                        help="Analysis depth (default: full)")
    parser.add_argument("--stream", action="store_true",
                        help="Stream AI analysis in real-time")

    args = parser.parse_args()

    pipeline = OsintPipeline()
    try:
        pipeline.run(
            target=args.target,
            scan_type=args.scan_type,
            mode=args.mode,
            stream=args.stream,
        )
    except KeyboardInterrupt:
        console.print("\n[yellow]⚠️  Pipeline interrupted by user[/yellow]")
    except Exception as e:
        console.print(f"\n[red]❌ Pipeline error: {e}[/red]")
        logger.exception("Pipeline crashed")
    finally:
        pipeline.close()


if __name__ == "__main__":
    main()
