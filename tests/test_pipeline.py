#!/usr/bin/env python3
"""
🧪 Full Pipeline Test
Traces data from Scanner -> SpiderFoot -> Backend -> Neo4j.
"""

import sys
import os
import asyncio
import logging
from pprint import pprint

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scout.scanner import OsintScanner
from graph.neo4j_manager import Neo4jManager
from config import settings

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test.pipeline")

async def test_pipeline():
    target = "example.com"
    
    print(f"🔍 1. Initializing Scanner...")
    scanner = OsintScanner()
    
    if not scanner.spiderfoot_available:
        print("❌ SpiderFoot not detected as available by Scanner!")
        # We want to test SF, so this is a failure
    else:
        print("✅ Scanner detected SpiderFoot availability.")

    print(f"\n🚀 2. Running Scan on {target} (type: domain)...")
    # This calls the sync scan method
    scan_result = scanner.scan(target, "domain")
    
    print(f"\n📊 3. Analysis of Scan Results:")
    print(f"   - Status: {scan_result.status}")
    print(f"   - Scanner Used: {scan_result.scanner_used}")
    print(f"   - Entity Count: {scan_result.entity_count}")
    print(f"   - Errors: {scan_result.errors}")
    
    if scan_result.entity_count == 0:
        print("❌ No entities found! Check SpiderFoot integration.")
    else:
        print(f"✅ Found {scan_result.entity_count} entities.")
        # Print first 3 entities
        for i, e in enumerate(scan_result.entities[:3]):
            print(f"     [{i}] {e.type}: {e.value} (Source: {e.source})")

    print(f"\n💾 4. Loading into Neo4j...")
    graph = Neo4jManager()
    try:
        stats_before = graph.get_stats()
        print(f"   - Graph Before: {stats_before['nodes']} nodes")
        
        graph.load_scan_data(scan_result)
        
        stats_after = graph.get_stats()
        print(f"   - Graph After:  {stats_after['nodes']} nodes")
        
        # Verify specific data
        graph_data = graph.get_entity_graph(target)
        print(f"   - Graph Retrieval: {len(graph_data['nodes'])} nodes for target {target}")
        
        if len(graph_data['nodes']) > 1: # Target + at least one other
            print("✅ Data successfully persisted to Neo4j and retrieved.")
        else:
            print("❌ Graph data retrieval failed or empty.")
            
    except Exception as e:
        print(f"❌ Neo4j Error: {e}")
    finally:
        graph.close()

if __name__ == "__main__":
    # Run async test
    try:
        asyncio.run(test_pipeline())
    except KeyboardInterrupt:
        pass
