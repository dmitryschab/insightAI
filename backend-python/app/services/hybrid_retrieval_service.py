"""
Hybrid Retrieval Service for Graph RAG

Combines multiple retrieval methods:
1. Vector similarity search (embeddings)
2. Graph-based retrieval (entity relationships)
3. Keyword/BM25 search

Uses weighted score fusion for final ranking.
"""

import logging
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass
from uuid import UUID
import re

from sqlalchemy.orm import Session
from sqlalchemy import text

from app.config import settings
from app.services.graph_builder_service import GraphBuilderService
from app.services.embedding_service import EmbeddingService

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    """Represents a retrieval result with multiple scores."""
    chunk_id: str
    document_id: str
    content: str
    vector_score: float = 0.0
    graph_score: float = 0.0
    keyword_score: float = 0.0
    combined_score: float = 0.0
    metadata: Dict[str, Any] = None


class HybridRetrievalService:
    """
    Service for hybrid retrieval combining vector, graph, and keyword search.
    """

    def __init__(self, db: Session, embedding_service: Optional[EmbeddingService] = None):
        """
        Initialize hybrid retrieval service.

        Args:
            db: Database session
            embedding_service: Optional embedding service (will create if not provided)
        """
        self.db = db
        self.embedding_service = embedding_service
        self.graph_service = GraphBuilderService(db)

        if self.embedding_service is None:
            provider = "ollama" if settings.use_ollama else "openai"
            self.embedding_service = EmbeddingService(provider=provider)

    def vector_search(
        self,
        query: str,
        top_k: int = 10,
        document_id: Optional[str] = None
    ) -> List[RetrievalResult]:
        """
        Perform vector similarity search.

        Args:
            query: Query text
            top_k: Number of results to return
            document_id: Optional document filter

        Returns:
            List of RetrievalResult objects with vector scores
        """
        try:
            # Generate query embedding
            query_embedding = self.embedding_service.embed_query(query)

            # Build SQL query
            sql = """
                SELECT
                    id,
                    document_id,
                    content,
                    chunk_metadata,
                    1 - (embedding <=> :query_embedding) as similarity
                FROM document_embeddings
            """

            params = {"query_embedding": query_embedding}

            if document_id:
                sql += " WHERE document_id = :document_id"
                params["document_id"] = UUID(document_id)

            sql += " ORDER BY embedding <=> :query_embedding"
            sql += f" LIMIT {top_k}"

            result = self.db.execute(text(sql), params)
            rows = result.fetchall()

            results = []
            for row in rows:
                results.append(RetrievalResult(
                    chunk_id=str(row[0]),
                    document_id=str(row[1]),
                    content=row[2],
                    vector_score=float(row[4]),
                    metadata=row[3] if row[3] else {}
                ))

            logger.debug(f"Vector search returned {len(results)} results")
            return results

        except Exception as e:
            logger.error(f"Vector search failed: {e}")
            return []

    def keyword_search(
        self,
        query: str,
        top_k: int = 10,
        document_id: Optional[str] = None
    ) -> List[RetrievalResult]:
        """
        Perform keyword-based search using PostgreSQL full-text search.

        Args:
            query: Query text
            top_k: Number of results to return
            document_id: Optional document filter

        Returns:
            List of RetrievalResult objects with keyword scores
        """
        try:
            # Clean query for full-text search
            query_cleaned = re.sub(r'[^\w\s]', ' ', query)

            # Build SQL query using ts_rank for scoring
            sql = """
                SELECT
                    id,
                    document_id,
                    content,
                    chunk_metadata,
                    ts_rank(
                        to_tsvector('english', content),
                        plainto_tsquery('english', :query)
                    ) as rank
                FROM document_embeddings
                WHERE to_tsvector('english', content) @@ plainto_tsquery('english', :query)
            """

            params = {"query": query_cleaned}

            if document_id:
                sql += " AND document_id = :document_id"
                params["document_id"] = UUID(document_id)

            sql += " ORDER BY rank DESC"
            sql += f" LIMIT {top_k}"

            result = self.db.execute(text(sql), params)
            rows = result.fetchall()

            results = []
            for row in rows:
                results.append(RetrievalResult(
                    chunk_id=str(row[0]),
                    document_id=str(row[1]),
                    content=row[2],
                    keyword_score=float(row[4]) if row[4] else 0.0,
                    metadata=row[3] if row[3] else {}
                ))

            logger.debug(f"Keyword search returned {len(results)} results")
            return results

        except Exception as e:
            logger.error(f"Keyword search failed: {e}")
            return []

    def graph_search(
        self,
        query: str,
        top_k: int = 10,
        document_id: Optional[str] = None
    ) -> List[RetrievalResult]:
        """
        Perform graph-based search using entity extraction and relationships.

        Strategy:
        1. Extract entities from query
        2. Find matching entities in graph
        3. Expand via graph traversal
        4. Retrieve chunks containing these entities

        Args:
            query: Query text
            top_k: Number of results to return
            document_id: Optional document filter

        Returns:
            List of RetrievalResult objects with graph scores
        """
        try:
            # Extract entities from query (simplified - could use entity extraction service)
            query_entities = self._extract_query_entities(query)

            if not query_entities:
                logger.debug("No entities found in query for graph search")
                return []

            # Find matching entities in database
            matching_entities = self._find_matching_entities(
                query_entities,
                document_id=document_id
            )

            if not matching_entities:
                logger.debug("No matching entities found in graph")
                return []

            # Expand entity set via graph traversal
            entity_ids = [e["id"] for e in matching_entities]
            expanded_entities = self.graph_service.expand_from_entities(
                entity_ids,
                max_hops=2
            )

            # Get chunks containing these entities
            results = self._get_chunks_for_entities(
                list(expanded_entities),
                top_k=top_k,
                document_id=document_id
            )

            logger.debug(f"Graph search returned {len(results)} results")
            return results

        except Exception as e:
            logger.error(f"Graph search failed: {e}")
            return []

    def _extract_query_entities(self, query: str) -> List[str]:
        """
        Extract potential entity mentions from query.

        Simple implementation - could be enhanced with entity extraction service.

        Args:
            query: Query text

        Returns:
            List of potential entity mentions
        """
        # For now, use simple heuristics
        # In production, use EntityExtractionService
        words = query.split()

        # Look for capitalized words (potential named entities)
        entities = []
        for word in words:
            if word[0].isupper() and len(word) > 3:
                entities.append(word.lower())

        # Also include significant n-grams
        for i in range(len(words) - 1):
            bigram = f"{words[i]} {words[i+1]}"
            if len(bigram) > 6:
                entities.append(bigram.lower())

        return entities

    def _find_matching_entities(
        self,
        query_entities: List[str],
        document_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Find entities in database matching query entities.

        Args:
            query_entities: List of entity mentions from query
            document_id: Optional document filter

        Returns:
            List of matching entity dictionaries
        """
        if not query_entities:
            return []

        try:
            # Use ILIKE for case-insensitive partial matching
            sql = """
                SELECT DISTINCT id, entity_text, entity_type, confidence
                FROM document_entities
                WHERE (
            """

            # Build OR conditions for each query entity
            conditions = []
            params = {}
            for i, entity in enumerate(query_entities):
                param_name = f"entity_{i}"
                conditions.append(f"LOWER(entity_text) LIKE :{param_name}")
                params[param_name] = f"%{entity.lower()}%"

            sql += " OR ".join(conditions)
            sql += ")"

            if document_id:
                sql += " AND document_id = :document_id"
                params["document_id"] = UUID(document_id)

            sql += " ORDER BY confidence DESC LIMIT 20"

            result = self.db.execute(text(sql), params)
            rows = result.fetchall()

            entities = []
            for row in rows:
                entities.append({
                    "id": str(row[0]),
                    "text": row[1],
                    "type": row[2],
                    "confidence": row[3]
                })

            return entities

        except Exception as e:
            logger.error(f"Error finding matching entities: {e}")
            return []

    def _get_chunks_for_entities(
        self,
        entity_ids: List[str],
        top_k: int = 10,
        document_id: Optional[str] = None
    ) -> List[RetrievalResult]:
        """
        Retrieve chunks containing specified entities.

        Args:
            entity_ids: List of entity IDs
            top_k: Number of results to return
            document_id: Optional document filter

        Returns:
            List of RetrievalResult objects
        """
        if not entity_ids:
            return []

        try:
            # Get chunks containing these entities
            sql = """
                SELECT
                    de.chunk_id,
                    de.document_id,
                    e.content,
                    e.chunk_metadata,
                    COUNT(DISTINCT de.id) as entity_count,
                    AVG(de.confidence) as avg_confidence
                FROM document_entities de
                JOIN document_embeddings e ON de.chunk_id = e.id::text
                WHERE de.id = ANY(:entity_ids)
            """

            params = {"entity_ids": [UUID(eid) for eid in entity_ids]}

            if document_id:
                sql += " AND de.document_id = :document_id"
                params["document_id"] = UUID(document_id)

            sql += """
                GROUP BY de.chunk_id, de.document_id, e.content, e.chunk_metadata
                ORDER BY entity_count DESC, avg_confidence DESC
            """
            sql += f" LIMIT {top_k}"

            result = self.db.execute(text(sql), params)
            rows = result.fetchall()

            results = []
            for row in rows:
                # Graph score based on entity count and confidence
                graph_score = min(float(row[4]) * 0.3 + float(row[5]), 1.0)

                results.append(RetrievalResult(
                    chunk_id=str(row[0]),
                    document_id=str(row[1]),
                    content=row[2],
                    graph_score=graph_score,
                    metadata=row[3] if row[3] else {}
                ))

            return results

        except Exception as e:
            logger.error(f"Error getting chunks for entities: {e}")
            return []

    def hybrid_search(
        self,
        query: str,
        top_k: int = 10,
        document_id: Optional[str] = None,
        use_vector: bool = True,
        use_graph: bool = True,
        use_keyword: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Perform hybrid search combining multiple retrieval methods.

        Args:
            query: Query text
            top_k: Number of final results to return
            document_id: Optional document filter
            use_vector: Whether to use vector search
            use_graph: Whether to use graph search
            use_keyword: Whether to use keyword search

        Returns:
            List of ranked results with combined scores
        """
        all_results = {}  # chunk_id -> RetrievalResult

        # Perform each search method
        if use_vector:
            vector_results = self.vector_search(query, top_k=top_k * 2, document_id=document_id)
            for result in vector_results:
                if result.chunk_id in all_results:
                    all_results[result.chunk_id].vector_score = result.vector_score
                else:
                    all_results[result.chunk_id] = result

        if use_graph and settings.enable_graph_rag:
            graph_results = self.graph_search(query, top_k=top_k * 2, document_id=document_id)
            for result in graph_results:
                if result.chunk_id in all_results:
                    all_results[result.chunk_id].graph_score = result.graph_score
                else:
                    all_results[result.chunk_id] = result

        if use_keyword:
            keyword_results = self.keyword_search(query, top_k=top_k * 2, document_id=document_id)
            for result in keyword_results:
                if result.chunk_id in all_results:
                    all_results[result.chunk_id].keyword_score = result.keyword_score
                else:
                    all_results[result.chunk_id] = result

        # Combine scores using weighted fusion
        for chunk_id, result in all_results.items():
            combined_score = (
                result.vector_score * settings.hybrid_vector_weight +
                result.graph_score * settings.hybrid_graph_weight +
                result.keyword_score * settings.hybrid_keyword_weight
            )
            result.combined_score = combined_score

        # Sort by combined score and return top_k
        ranked_results = sorted(
            all_results.values(),
            key=lambda x: x.combined_score,
            reverse=True
        )[:top_k]

        # Convert to dictionaries
        final_results = []
        for result in ranked_results:
            final_results.append({
                "chunk_id": result.chunk_id,
                "document_id": result.document_id,
                "content": result.content,
                "scores": {
                    "vector": result.vector_score,
                    "graph": result.graph_score,
                    "keyword": result.keyword_score,
                    "combined": result.combined_score
                },
                "metadata": result.metadata
            })

        logger.info(f"Hybrid search returned {len(final_results)} results for query: {query[:50]}...")
        return final_results

    def get_related_chunks(
        self,
        chunk_id: str,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Find chunks related to a given chunk via shared entities.

        Args:
            chunk_id: Source chunk ID
            top_k: Number of related chunks to return

        Returns:
            List of related chunk dictionaries
        """
        try:
            # Get entities in the source chunk
            entity_query = """
                SELECT id
                FROM document_entities
                WHERE chunk_id = :chunk_id
            """

            result = self.db.execute(text(entity_query), {"chunk_id": chunk_id})
            entity_ids = [str(row[0]) for row in result.fetchall()]

            if not entity_ids:
                return []

            # Find other chunks with shared entities
            related_query = """
                SELECT
                    de.chunk_id,
                    de.document_id,
                    e.content,
                    COUNT(DISTINCT de.id) as shared_entities
                FROM document_entities de
                JOIN document_embeddings e ON de.chunk_id = e.id::text
                WHERE de.id = ANY(:entity_ids)
                AND de.chunk_id != :chunk_id
                GROUP BY de.chunk_id, de.document_id, e.content
                ORDER BY shared_entities DESC
                LIMIT :top_k
            """

            result = self.db.execute(
                text(related_query),
                {
                    "entity_ids": [UUID(eid) for eid in entity_ids],
                    "chunk_id": chunk_id,
                    "top_k": top_k
                }
            )

            rows = result.fetchall()

            related_chunks = []
            for row in rows:
                related_chunks.append({
                    "chunk_id": str(row[0]),
                    "document_id": str(row[1]),
                    "content": row[2],
                    "shared_entities": row[3]
                })

            return related_chunks

        except Exception as e:
            logger.error(f"Error finding related chunks: {e}")
            return []
