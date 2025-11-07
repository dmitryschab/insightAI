"""
Graph Builder Service for Graph RAG

Builds and analyzes knowledge graphs using NetworkX.
Provides graph traversal, path finding, and community detection.
"""

import logging
from typing import List, Dict, Any, Optional, Set, Tuple
from uuid import UUID
import json

import networkx as nx
try:
    import community as community_louvain
    LOUVAIN_AVAILABLE = True
except ImportError:
    LOUVAIN_AVAILABLE = False
    logging.warning("python-louvain not available. Install with: pip install python-louvain")

from sqlalchemy.orm import Session
from sqlalchemy import text

from app.config import settings

logger = logging.getLogger(__name__)


class GraphBuilderService:
    """
    Service for building and analyzing knowledge graphs.

    Uses NetworkX for graph construction and analysis.
    """

    def __init__(self, db: Session):
        """
        Initialize graph builder service.

        Args:
            db: Database session
        """
        self.db = db
        self.graph = None

    def build_graph(
        self,
        document_id: Optional[str] = None,
        min_confidence: Optional[float] = None
    ) -> nx.Graph:
        """
        Build knowledge graph from entities and relationships.

        Args:
            document_id: Optional filter for specific document
            min_confidence: Minimum relationship confidence (default from settings)

        Returns:
            NetworkX graph object
        """
        if min_confidence is None:
            min_confidence = settings.min_relationship_confidence

        try:
            # Build query to get relationships
            query = """
                SELECT
                    r.id,
                    r.source_entity_id,
                    r.target_entity_id,
                    r.relationship_type,
                    r.confidence,
                    r.evidence,
                    r.bidirectional,
                    e1.entity_text as source_text,
                    e1.entity_type as source_type,
                    e2.entity_text as target_text,
                    e2.entity_type as target_type
                FROM entity_relationships r
                JOIN document_entities e1 ON r.source_entity_id = e1.id
                JOIN document_entities e2 ON r.target_entity_id = e2.id
                WHERE r.confidence >= :min_confidence
            """

            params = {"min_confidence": min_confidence}

            if document_id:
                query += " AND r.document_id = :document_id"
                params["document_id"] = document_id

            result = self.db.execute(text(query), params)
            relationships = result.fetchall()

            # Create graph
            G = nx.Graph()  # Undirected graph for bidirectional relationships

            # Add nodes and edges
            for rel in relationships:
                (rel_id, source_id, target_id, rel_type, confidence, evidence,
                 bidirectional, source_text, source_type, target_text, target_type) = rel

                # Add nodes with attributes
                G.add_node(
                    str(source_id),
                    entity_text=source_text,
                    entity_type=source_type
                )
                G.add_node(
                    str(target_id),
                    entity_text=target_text,
                    entity_type=target_type
                )

                # Add edge with attributes
                G.add_edge(
                    str(source_id),
                    str(target_id),
                    relationship_id=str(rel_id),
                    relationship_type=rel_type,
                    confidence=confidence,
                    evidence=evidence,
                    bidirectional=bidirectional
                )

            self.graph = G
            logger.info(f"Built graph with {G.number_of_nodes()} nodes and {G.number_of_edges()} edges")

            return G

        except Exception as e:
            logger.error(f"Error building graph: {e}")
            raise

    def find_shortest_path(
        self,
        source_entity_id: str,
        target_entity_id: str,
        max_depth: Optional[int] = None
    ) -> Optional[List[Dict[str, Any]]]:
        """
        Find shortest path between two entities.

        Args:
            source_entity_id: Source entity ID
            target_entity_id: Target entity ID
            max_depth: Maximum path depth (default from settings)

        Returns:
            List of nodes and edges in path, or None if no path exists
        """
        if self.graph is None:
            self.build_graph()

        if max_depth is None:
            max_depth = settings.max_graph_traversal_depth

        try:
            # Check if nodes exist
            if source_entity_id not in self.graph or target_entity_id not in self.graph:
                logger.warning(f"One or both entities not in graph: {source_entity_id}, {target_entity_id}")
                return None

            # Find shortest path
            path = nx.shortest_path(self.graph, source_entity_id, target_entity_id)

            if len(path) - 1 > max_depth:
                logger.warning(f"Path length {len(path)-1} exceeds max depth {max_depth}")
                return None

            # Build path details
            path_details = []
            for i in range(len(path) - 1):
                current = path[i]
                next_node = path[i + 1]

                # Get node data
                current_data = self.graph.nodes[current]
                next_data = self.graph.nodes[next_node]

                # Get edge data
                edge_data = self.graph.edges[current, next_node]

                path_details.append({
                    "source": {
                        "id": current,
                        "text": current_data.get("entity_text"),
                        "type": current_data.get("entity_type")
                    },
                    "target": {
                        "id": next_node,
                        "text": next_data.get("entity_text"),
                        "type": next_data.get("entity_type")
                    },
                    "relationship": {
                        "type": edge_data.get("relationship_type"),
                        "confidence": edge_data.get("confidence"),
                        "evidence": edge_data.get("evidence")
                    }
                })

            return path_details

        except nx.NetworkXNoPath:
            logger.info(f"No path exists between {source_entity_id} and {target_entity_id}")
            return None
        except Exception as e:
            logger.error(f"Error finding path: {e}")
            return None

    def find_neighbors(
        self,
        entity_id: str,
        max_hops: int = 1,
        relationship_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Find neighboring entities within N hops.

        Args:
            entity_id: Entity ID to start from
            max_hops: Maximum number of hops (default: 1)
            relationship_types: Optional filter for relationship types

        Returns:
            List of neighbor entities with relationship info
        """
        if self.graph is None:
            self.build_graph()

        if entity_id not in self.graph:
            logger.warning(f"Entity {entity_id} not in graph")
            return []

        neighbors = []
        visited = set()

        def traverse(node_id: str, depth: int):
            """Recursive graph traversal."""
            if depth > max_hops or node_id in visited:
                return

            visited.add(node_id)

            for neighbor in self.graph.neighbors(node_id):
                if neighbor == entity_id:
                    continue

                edge_data = self.graph.edges[node_id, neighbor]
                node_data = self.graph.nodes[neighbor]

                # Filter by relationship type if specified
                if relationship_types:
                    if edge_data.get("relationship_type") not in relationship_types:
                        continue

                neighbors.append({
                    "entity_id": neighbor,
                    "entity_text": node_data.get("entity_text"),
                    "entity_type": node_data.get("entity_type"),
                    "relationship_type": edge_data.get("relationship_type"),
                    "confidence": edge_data.get("confidence"),
                    "hops": depth
                })

                # Recursive traversal
                if depth < max_hops:
                    traverse(neighbor, depth + 1)

        traverse(entity_id, 0)

        return neighbors

    def detect_communities(
        self,
        algorithm: Optional[str] = None
    ) -> Dict[str, int]:
        """
        Detect communities/clusters in the graph.

        Args:
            algorithm: Algorithm to use ('louvain', 'label_propagation')
                      Default from settings

        Returns:
            Dictionary mapping entity_id to community_id
        """
        if self.graph is None:
            self.build_graph()

        if algorithm is None:
            algorithm = settings.community_detection_algorithm

        try:
            if algorithm == "louvain" and LOUVAIN_AVAILABLE:
                communities = community_louvain.best_partition(self.graph)
            elif algorithm == "label_propagation":
                communities_gen = nx.algorithms.community.label_propagation_communities(self.graph)
                communities = {}
                for comm_id, community_set in enumerate(communities_gen):
                    for node in community_set:
                        communities[node] = comm_id
            else:
                logger.warning(f"Algorithm {algorithm} not available, using label propagation")
                communities_gen = nx.algorithms.community.label_propagation_communities(self.graph)
                communities = {}
                for comm_id, community_set in enumerate(communities_gen):
                    for node in community_set:
                        communities[node] = comm_id

            logger.info(f"Detected {len(set(communities.values()))} communities using {algorithm}")
            return communities

        except Exception as e:
            logger.error(f"Error detecting communities: {e}")
            return {}

    def store_communities(
        self,
        communities: Dict[str, int],
        algorithm: str
    ) -> int:
        """
        Store community detection results in database.

        Args:
            communities: Dictionary mapping entity_id to community_id
            algorithm: Algorithm used for detection

        Returns:
            Number of community assignments stored
        """
        try:
            # Clear existing communities for this algorithm
            delete_query = """
                DELETE FROM entity_communities
                WHERE algorithm = :algorithm
            """
            self.db.execute(delete_query, {"algorithm": algorithm})

            # Insert new community assignments
            stored = 0
            for entity_id, community_id in communities.items():
                query = """
                    INSERT INTO entity_communities (
                        entity_id, community_id, algorithm, hierarchy_level
                    ) VALUES (
                        :entity_id, :community_id, :algorithm, 0
                    )
                """

                self.db.execute(
                    query,
                    {
                        "entity_id": UUID(entity_id),
                        "community_id": community_id,
                        "algorithm": algorithm
                    }
                )
                stored += 1

            self.db.commit()
            logger.info(f"Stored {stored} community assignments using {algorithm}")

            return stored

        except Exception as e:
            self.db.rollback()
            logger.error(f"Error storing communities: {e}")
            raise

    def get_graph_statistics(
        self,
        document_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Calculate graph statistics.

        Args:
            document_id: Optional filter for specific document

        Returns:
            Dictionary with graph statistics
        """
        if self.graph is None:
            self.build_graph(document_id=document_id)

        try:
            stats = {
                "node_count": self.graph.number_of_nodes(),
                "edge_count": self.graph.number_of_edges(),
                "density": nx.density(self.graph) if self.graph.number_of_nodes() > 0 else 0,
                "is_connected": nx.is_connected(self.graph),
            }

            if self.graph.number_of_nodes() > 0:
                # Connected components
                stats["connected_components"] = nx.number_connected_components(self.graph)

                # Average clustering coefficient
                stats["avg_clustering"] = nx.average_clustering(self.graph)

                # Degree centrality (top 10)
                degree_centrality = nx.degree_centrality(self.graph)
                top_nodes = sorted(
                    degree_centrality.items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:10]

                stats["top_central_nodes"] = [
                    {
                        "entity_id": node_id,
                        "entity_text": self.graph.nodes[node_id].get("entity_text"),
                        "centrality": centrality
                    }
                    for node_id, centrality in top_nodes
                ]

            return stats

        except Exception as e:
            logger.error(f"Error calculating graph statistics: {e}")
            return {}

    def expand_from_entities(
        self,
        entity_ids: List[str],
        max_hops: int = 2
    ) -> Set[str]:
        """
        Expand entity set by traversing graph.

        Useful for expanding search results with related entities.

        Args:
            entity_ids: Starting entity IDs
            max_hops: Maximum number of hops to expand

        Returns:
            Set of entity IDs (original + expanded)
        """
        if self.graph is None:
            self.build_graph()

        expanded = set(entity_ids)

        for entity_id in entity_ids:
            if entity_id not in self.graph:
                continue

            # Get neighbors within max_hops
            neighbors = self.find_neighbors(entity_id, max_hops=max_hops)
            expanded.update([n["entity_id"] for n in neighbors])

        logger.debug(f"Expanded {len(entity_ids)} entities to {len(expanded)} entities")
        return expanded

    def get_subgraph(
        self,
        entity_ids: List[str],
        include_neighbors: bool = True
    ) -> nx.Graph:
        """
        Extract subgraph containing specified entities.

        Args:
            entity_ids: Entity IDs to include
            include_neighbors: Whether to include direct neighbors

        Returns:
            NetworkX subgraph
        """
        if self.graph is None:
            self.build_graph()

        nodes_to_include = set(entity_ids)

        if include_neighbors:
            for entity_id in entity_ids:
                if entity_id in self.graph:
                    nodes_to_include.update(self.graph.neighbors(entity_id))

        # Create subgraph
        subgraph = self.graph.subgraph(nodes_to_include).copy()

        logger.debug(f"Created subgraph with {subgraph.number_of_nodes()} nodes")
        return subgraph
