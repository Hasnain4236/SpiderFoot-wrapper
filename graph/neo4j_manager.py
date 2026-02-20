"""
🕸️ Neo4jManager — Entity Relationship Graph
Stores OSINT data in Neo4j or falls back to in-memory graph.
"""

import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional
from collections import defaultdict

from config import settings

logger = logging.getLogger("osint.graph")


class InMemoryGraph:
    """
    In-memory graph fallback when Neo4j is unavailable.
    Mimics graph operations for the pipeline.
    """

    def __init__(self):
        self.nodes: dict[str, dict] = {}  # id -> {type, value, metadata, timestamp}
        self.edges: list[dict] = []  # [{source, target, relationship, metadata}]
        self._id_counter = 0

    def _make_id(self, entity_type: str, value: str) -> str:
        return f"{entity_type}:{value}"

    def add_node(self, entity_type: str, value: str, metadata: dict = None) -> str:
        node_id = self._make_id(entity_type, value)
        if node_id not in self.nodes:
            self.nodes[node_id] = {
                "id": node_id,
                "type": entity_type,
                "value": value,
                "metadata": metadata or {},
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "connections": 0,
            }
        return node_id

    def add_edge(self, source_id: str, target_id: str, relationship: str, metadata: dict = None):
        self.edges.append({
            "source": source_id,
            "target": target_id,
            "relationship": relationship,
            "metadata": metadata or {},
        })
        if source_id in self.nodes:
            self.nodes[source_id]["connections"] += 1
        if target_id in self.nodes:
            self.nodes[target_id]["connections"] += 1

    def get_high_risk_nodes(self, min_connections: int = 5, limit: int = 20) -> list[dict]:
        hubs = [n for n in self.nodes.values() if n["connections"] >= min_connections]
        hubs.sort(key=lambda x: -x["connections"])
        return hubs[:limit]

    def get_all_nodes(self) -> list[dict]:
        return list(self.nodes.values())

    def get_all_edges(self) -> list[dict]:
        return self.edges

    def get_entity_graph(self, target: str) -> dict:
        """Get the subgraph related to a target."""
        relevant_nodes = {}
        relevant_edges = []

        # Find all nodes that mention the target
        for node_id, node in self.nodes.items():
            if target.lower() in node["value"].lower():
                relevant_nodes[node_id] = node

        # Find connected nodes
        for edge in self.edges:
            if edge["source"] in relevant_nodes or edge["target"] in relevant_nodes:
                relevant_edges.append(edge)
                if edge["source"] not in relevant_nodes and edge["source"] in self.nodes:
                    relevant_nodes[edge["source"]] = self.nodes[edge["source"]]
                if edge["target"] not in relevant_nodes and edge["target"] in self.nodes:
                    relevant_nodes[edge["target"]] = self.nodes[edge["target"]]

        return {
            "nodes": list(relevant_nodes.values()),
            "edges": relevant_edges,
            "node_count": len(relevant_nodes),
            "edge_count": len(relevant_edges),
        }

    def clear_stale_data(self, hours: int = 48):
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        cutoff_iso = cutoff.isoformat()
        stale_ids = [
            nid for nid, n in self.nodes.items()
            if n.get("timestamp", "") < cutoff_iso
        ]
        for nid in stale_ids:
            del self.nodes[nid]
        self.edges = [
            e for e in self.edges
            if e["source"] not in stale_ids and e["target"] not in stale_ids
        ]
        return len(stale_ids)

    def stats(self) -> dict:
        type_counts = defaultdict(int)
        for n in self.nodes.values():
            type_counts[n["type"]] += 1
        return {
            "total_nodes": len(self.nodes),
            "total_edges": len(self.edges),
            "types": dict(type_counts),
        }


class Neo4jManager:
    """
    Graph database manager — uses Neo4j when available, in-memory fallback otherwise.
    """

    def __init__(self):
        self.neo4j_available = False
        self.driver = None
        self.memory_graph = InMemoryGraph()

        # Try Neo4j connection
        try:
            from neo4j import GraphDatabase
            self.driver = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
            )
            self.driver.verify_connectivity()
            self.neo4j_available = True
            logger.info("✅ Neo4j connected")
        except Exception as e:
            logger.info(f"⚠️  Neo4j unavailable — using in-memory graph ({e})")
            self.neo4j_available = False

    def load_scan_data(self, scan_result) -> dict:
        """
        Load scan results into the graph.
        Returns stats about what was loaded.
        """
        entities = scan_result.entities if hasattr(scan_result, 'entities') else scan_result
        target = scan_result.target if hasattr(scan_result, 'target') else "unknown"

        if self.neo4j_available:
            return self._load_neo4j(target, entities)
        else:
            return self._load_memory(target, entities)

    def _load_memory(self, target: str, entities) -> dict:
        """Load data into in-memory graph."""
        # Create target node
        target_id = self.memory_graph.add_node("target", target, {"role": "scan_target"})

        loaded = 0
        for entity in entities:
            e_type = entity.entity_type if hasattr(entity, 'entity_type') else entity.get("type", "unknown")
            e_value = entity.value if hasattr(entity, 'value') else entity.get("value", "")
            e_source = entity.source if hasattr(entity, 'source') else entity.get("source", "")
            e_meta = entity.metadata if hasattr(entity, 'metadata') else entity.get("metadata", {})

            node_id = self.memory_graph.add_node(e_type, e_value, e_meta)
            self.memory_graph.add_edge(target_id, node_id, f"HAS_{e_type.upper()}", {"source": e_source})
            loaded += 1

        # Create inter-entity relationships
        self._build_relationships(entities)

        stats = self.memory_graph.stats()
        stats["loaded_this_scan"] = loaded
        logger.info(f"📊 Loaded {loaded} entities into memory graph")
        return stats

    def _load_neo4j(self, target: str, entities) -> dict:
        """Load data into Neo4j with full rich metadata."""
        loaded = 0

        with self.driver.session() as session:
            # Create target node
            session.run(
                "MERGE (t:Target {value: $value}) "
                "ON CREATE SET t.timestamp = $ts, t.first_seen = $ts "
                "ON MATCH SET t.last_seen = $ts",
                value=target,
                ts=datetime.now(timezone.utc).isoformat()
            )

            for entity in entities:
                e_type = entity.entity_type if hasattr(entity, 'entity_type') else entity.get("type", "unknown")
                e_value = entity.value if hasattr(entity, 'value') else entity.get("value", "")
                e_source = entity.source if hasattr(entity, 'source') else entity.get("source", "")
                e_conf = entity.confidence if hasattr(entity, 'confidence') else entity.get("confidence", "medium")
                e_meta = entity.metadata if hasattr(entity, 'metadata') else entity.get("metadata", {})

                # Normalize label
                label = e_type.replace(" ", "").capitalize()
                
                # Store full metadata as JSON string (Neo4j limitation on nested maps)
                meta_json = json.dumps(e_meta)

                # Create entity node
                session.run(
                    f"MERGE (e:{label} {{value: $value}}) "
                    f"ON CREATE SET e.first_seen = $ts, e.source = $source "
                    f"SET e.last_seen = $ts, e.confidence = $conf, e.metadata = $meta, e.type = $type",
                    value=e_value,
                    source=e_source,
                    conf=e_conf,
                    ts=datetime.now(timezone.utc).isoformat(),
                    meta=meta_json,
                    type=e_type
                )

                # Create relationship to target
                # If source is "spiderfoot:..." use that as relationship type suffix if possible, else generic HAS_...
                rel_type = f"HAS_{e_type.upper().replace(' ', '_')}"
                session.run(
                    f"MATCH (t:Target {{value: $target}}), (e:{label} {{value: $value}}) "
                    f"MERGE (t)-[r:{rel_type}]->(e) "
                    f"SET r.source = $source, r.last_verify = $ts",
                    target=target,
                    value=e_value,
                    source=e_source,
                    ts=datetime.now(timezone.utc).isoformat()
                )
                loaded += 1
            
            # Create inter-entity relationships (Shared Infrastructure)
            self._build_neo4j_relationships(session, entities)

        logger.info(f"📊 Loaded {loaded} rich entities into Neo4j")
        return {"loaded_this_scan": loaded, "backend": "neo4j"}

    def _build_neo4j_relationships(self, session, entities):
        """Build derived relationships between entities in Neo4j."""
        # We can run Cypher queries to link entities that share properties
        # 1. Shared IPs (Domains hosted on same IP)
        session.run("""
            MATCH (d1:Domain)-[r1]->(i:Ip)<-[r2]-(d2:Domain)
            WHERE d1 <> d2
            MERGE (d1)-[:SHARED_IP]->(d2)
        """)
        
        # 2. Shared Email (Entities linked to same Email)
        session.run("""
            MATCH (n1)-[]->(e:Email)<-[]-(n2)
            WHERE n1 <> n2 AND labels(n1) <> ['Target'] AND labels(n2) <> ['Target']
            MERGE (n1)-[:SHARED_EMAIL]->(n2)
        """)

    def _build_relationships(self, entities):
        """Create inter-entity relationships based on shared metadata."""
        entity_list = []
        for e in entities:
            e_type = e.entity_type if hasattr(e, 'entity_type') else e.get("type", "")
            e_value = e.value if hasattr(e, 'value') else e.get("value", "")
            e_meta = e.metadata if hasattr(e, 'metadata') else e.get("metadata", {})
            entity_list.append((e_type, e_value, e_meta))

        # Link entities that share metadata (e.g., same domain, same IP)
        for i, (t1, v1, m1) in enumerate(entity_list):
            for j, (t2, v2, m2) in enumerate(entity_list):
                if i >= j:
                    continue
                # Link if they share a domain reference
                if t1 != t2:
                    shared_keys = set(m1.keys()) & set(m2.keys())
                    for key in shared_keys:
                        if m1[key] == m2[key] and key in ("domain", "ip", "email"):
                            id1 = self.memory_graph._make_id(t1, v1)
                            id2 = self.memory_graph._make_id(t2, v2)
                            if id1 in self.memory_graph.nodes and id2 in self.memory_graph.nodes:
                                self.memory_graph.add_edge(id1, id2, f"SHARED_{key.upper()}")

    def get_high_risk_nodes(self, min_connections: int = None, limit: int = None) -> list[dict]:
        """Get nodes with the most connections (intelligence hubs)."""
        min_conn = min_connections or settings.HIGH_RISK_THRESHOLD
        max_nodes = limit or settings.MAX_HUB_NODES

        if self.neo4j_available:
            with self.driver.session() as session:
                result = session.run(
                    "MATCH (n)-[r]->(m) "
                    "WITH n, count(r) as connections "
                    "WHERE connections > $min_conn "
                    "RETURN n.value as value, labels(n)[0] as type, connections "
                    "ORDER BY connections DESC LIMIT $limit",
                    min_conn=min_conn,
                    limit=max_nodes
                )
                return [dict(record) for record in result]
        else:
            return self.memory_graph.get_high_risk_nodes(min_conn, max_nodes)

    def get_entity_graph(self, target: str) -> dict:
        """Get multi-hop entity graph for visualization (Target -> Entity -> Entity)."""
        if self.neo4j_available:
            with self.driver.session() as session:
                # Retrieve nodes up to 2 hops away to show connections
                result = session.run(
                    "MATCH (t:Target {value: $target})-[r1*1..2]-(n) "
                    "RETURN DISTINCT n, labels(n) as labels, startNode(last(r1)) as source, endNode(last(r1)) as target, type(last(r1)) as rel",
                    target=target
                )
                
                nodes = {}
                edges = []
                
                # Always add target first
                nodes[target] = {"id": target, "type": "target", "value": target, "group": "target"}

                for record in result:
                    n = record["n"]
                    n_labels = record["labels"]
                    # Clean up node data
                    n_props = dict(n)
                    n_id = n_props.get("value")
                    n_type = n_labels[0] if n_labels else "Unknown"
                    
                    if n_id not in nodes:
                         # Parse metadata back if it's a string
                        meta = n_props.get("metadata", "{}")
                        try:
                            if isinstance(meta, str): meta = json.loads(meta)
                        except: meta = {}
                        
                        nodes[n_id] = {
                            "id": n_id,
                            "type": n_type.lower(),
                            "value": n_id,
                            "metadata": meta,
                            "confidence": n_props.get("confidence", "medium"),
                            "group": "entity"
                        }
                    
                    # Edge
                    src = record["source"]["value"]
                    dst = record["target"]["value"]
                    rel = record["rel"]
                    
                    edge_id = f"{src}_{rel}_{dst}"
                    edges.append({
                        "id": edge_id,
                        "source": src,
                        "target": dst,
                        "relationship": rel
                    })

                return {
                    "nodes": list(nodes.values()),
                    "edges": edges,
                    "node_count": len(nodes),
                    "edge_count": len(edges)
                }
        else:
            return self.memory_graph.get_entity_graph(target)

    def get_stats(self) -> dict:
        """Get graph statistics."""
        if self.neo4j_available:
            with self.driver.session() as session:
                node_count = session.run("MATCH (n) RETURN count(n) as c").single()["c"]
                edge_count = session.run("MATCH ()-[r]->() RETURN count(r) as c").single()["c"]
                return {"total_nodes": node_count, "total_edges": edge_count, "backend": "neo4j"}
        else:
            stats = self.memory_graph.stats()
            stats["backend"] = "in_memory"
            return stats

    def clear_stale_data(self, hours: int = None) -> int:
        """Remove data older than the freshness cutoff."""
        h = hours or settings.FRESHNESS_HOURS
        if self.neo4j_available:
            cutoff = (datetime.now(timezone.utc) - timedelta(hours=h)).isoformat()
            with self.driver.session() as session:
                result = session.run(
                    "MATCH (n) WHERE n.timestamp < $cutoff DETACH DELETE n RETURN count(n) as deleted",
                    cutoff=cutoff
                )
                deleted = result.single()["deleted"]
                logger.info(f"🗑️  Cleared {deleted} stale nodes from Neo4j")
                return deleted
        else:
            deleted = self.memory_graph.clear_stale_data(h)
            logger.info(f"🗑️  Cleared {deleted} stale nodes from memory graph")
            return deleted

    def close(self):
        """Close the Neo4j driver."""
        if self.driver:
            self.driver.close()
