"""
Relationship Extraction Service for Graph RAG

Extracts relationships between entities using:
1. Co-occurrence detection (entities appearing in same context)
2. Claude Sonnet LLM for relationship classification
"""

import logging
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from uuid import UUID
import json

from anthropic import Anthropic
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.config import settings

logger = logging.getLogger(__name__)


@dataclass
class EntityRelationship:
    """Represents a relationship between two entities."""
    source_entity_id: UUID
    target_entity_id: UUID
    relationship_type: str
    confidence: float
    evidence: Optional[str] = None
    bidirectional: bool = False
    metadata: Dict[str, Any] = None


class RelationshipExtractionService:
    """
    Service for extracting relationships between entities.

    Methods:
    1. Co-occurrence based: Entities appearing together in same chunk
    2. LLM-based: Claude Sonnet for semantic relationship classification
    """

    # Standard relationship types
    RELATIONSHIP_TYPES = {
        "MENTIONS": "One entity mentions or references another",
        "DESCRIBES": "One entity describes or defines another",
        "RELATES_TO": "General semantic relationship",
        "CONTAINS": "One entity contains or includes another",
        "PART_OF": "One entity is part of another",
        "CONTRADICTS": "Entities express contradicting information",
        "EXTENDS": "One entity extends or builds upon another",
        "CITES": "One entity cites or references another",
        "CAUSES": "One entity causes or leads to another",
        "SIMILAR_TO": "Entities are similar or related",
    }

    def __init__(self, db: Session):
        """
        Initialize relationship extraction service.

        Args:
            db: Database session
        """
        self.db = db
        self.anthropic_client = None

        # Initialize Claude Sonnet
        if settings.use_llm_entity_fallback and settings.anthropic_api_key:
            self.anthropic_client = Anthropic(api_key=settings.anthropic_api_key)
            logger.info("Claude Sonnet enabled for relationship extraction")

    @staticmethod
    def should_include_entity(entity_text: str, entity_type: str) -> bool:
        """Filter out unwanted entities (numbers, very short, etc.)."""
        # Exclude numeric types
        if entity_type in ['CARDINAL', 'ORDINAL', 'QUANTITY', 'PERCENT', 'MONEY']:
            return False

        # Exclude if text is purely numeric
        if entity_text.replace('.', '').replace(',', '').isdigit():
            return False

        # Exclude very short entities (< 3 chars) unless they're known acronyms
        if len(entity_text) < 3 and entity_type not in ['ORG', 'PRODUCT']:
            return False

        # Exclude common stop words
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for'}
        if entity_text.lower() in stop_words:
            return False

        return True

    def extract_co_occurrence_relationships(
        self,
        chunk_id: str,
        document_id: str,
        window_size: int = 300  # Increased from 100 to 300
    ) -> List[EntityRelationship]:
        """
        Extract relationships based on entity co-occurrence in same chunk.

        Args:
            chunk_id: Chunk ID to analyze
            document_id: Document ID
            window_size: Character window for co-occurrence (default: 300)

        Returns:
            List of EntityRelationship objects
        """
        relationships = []

        try:
            # Get all entities in this chunk
            query = """
                SELECT id, entity_text, entity_type, start_position, end_position
                FROM document_entities
                WHERE chunk_id = :chunk_id
                ORDER BY start_position
            """

            result = self.db.execute(text(query), {"chunk_id": chunk_id})
            all_entities = result.fetchall()

            # Filter out unwanted entities
            entities = [
                e for e in all_entities
                if self.should_include_entity(e[1], e[2])  # e[1]=text, e[2]=type
            ]

            if len(entities) < 2:
                logger.info(f"Chunk {chunk_id}: Only {len(entities)} valid entities after filtering (from {len(all_entities)} total)")
                return relationships

            logger.info(f"Chunk {chunk_id}: {len(entities)} valid entities (filtered from {len(all_entities)})")

            # Find co-occurring entities within window
            for i, entity1 in enumerate(entities):
                for entity2 in entities[i + 1:]:
                    e1_id, e1_text, e1_type, e1_start, e1_end = entity1
                    e2_id, e2_text, e2_type, e2_start, e2_end = entity2

                    # Skip if positions are None
                    if e1_start is None or e2_start is None:
                        continue

                    # Calculate distance between entities
                    distance = abs(e2_start - e1_end)

                    if distance <= window_size:
                        # Entities are close enough - create relationship
                        confidence = max(0.5, 1.0 - (distance / window_size) * 0.4)  # 0.5-1.0 range

                        relationships.append(EntityRelationship(
                            source_entity_id=e1_id,
                            target_entity_id=e2_id,
                            relationship_type="RELATES_TO",
                            confidence=min(confidence, 1.0),
                            evidence=f"Co-occurrence within {distance} characters",
                            bidirectional=True,
                            metadata={
                                "extraction_method": "co-occurrence",
                                "distance": distance,
                                "chunk_id": chunk_id
                            }
                        ))

            logger.info(f"Found {len(relationships)} co-occurrence relationships in chunk {chunk_id}")

        except Exception as e:
            logger.error(f"Error extracting co-occurrence relationships: {e}")

        return relationships

    def extract_relationships_with_llm(
        self,
        chunk_text: str,
        entities: List[Dict[str, Any]],
        chunk_id: str
    ) -> List[EntityRelationship]:
        """
        Extract semantic relationships using Claude Sonnet.

        Args:
            chunk_text: Text content of the chunk
            entities: List of entity dictionaries with id, text, type
            chunk_id: Chunk ID

        Returns:
            List of EntityRelationship objects
        """
        if not self.anthropic_client or len(entities) < 2:
            return []

        relationships = []

        try:
            # Format entities for prompt
            entity_list = "\n".join([
                f"{i+1}. {e['entity_text']} ({e['entity_type']}) [ID: {e['id']}]"
                for i, e in enumerate(entities)
            ])

            # Limit chunk text length
            if len(chunk_text) > 1500:
                chunk_text = chunk_text[:1500] + "..."

            prompt = f"""Analyze the following text and identify semantic relationships between the entities listed below.

Text:
{chunk_text}

Entities:
{entity_list}

For each meaningful relationship you find, specify:
1. Source entity number
2. Target entity number
3. Relationship type (choose from: {', '.join(self.RELATIONSHIP_TYPES.keys())})
4. Confidence (0.0-1.0)
5. Brief evidence/explanation

Return relationships in this format:
[Source#] -> [Target#] | [Type] | [Confidence] | [Evidence]

Example:
1 -> 3 | DESCRIBES | 0.9 | Entity 1 provides a definition of Entity 3
2 -> 5 | PART_OF | 0.85 | Entity 2 is mentioned as a component of Entity 5

Only include relationships explicitly supported by the text. Be precise and conservative."""

            response = self.anthropic_client.messages.create(
                model="claude-sonnet-4-5-20250929",
                max_tokens=1024,
                temperature=0.2,
                messages=[{
                    "role": "user",
                    "content": prompt
                }]
            )

            # Parse response
            response_text = response.content[0].text

            for line in response_text.strip().split('\n'):
                line = line.strip()
                if not line or line.startswith('#') or '->' not in line:
                    continue

                try:
                    # Parse format: 1 -> 3 | DESCRIBES | 0.9 | Evidence text
                    parts = line.split('|')
                    if len(parts) < 4:
                        continue

                    # Parse source and target
                    arrow_parts = parts[0].strip().split('->')
                    source_num = int(arrow_parts[0].strip()) - 1
                    target_num = int(arrow_parts[1].strip()) - 1

                    if source_num < 0 or source_num >= len(entities) or \
                       target_num < 0 or target_num >= len(entities):
                        continue

                    relationship_type = parts[1].strip()
                    confidence = float(parts[2].strip())
                    evidence = parts[3].strip() if len(parts) > 3 else None

                    # Validate relationship type
                    if relationship_type not in self.RELATIONSHIP_TYPES:
                        relationship_type = "RELATES_TO"

                    relationships.append(EntityRelationship(
                        source_entity_id=UUID(entities[source_num]['id']),
                        target_entity_id=UUID(entities[target_num]['id']),
                        relationship_type=relationship_type,
                        confidence=min(max(confidence, 0.0), 1.0),
                        evidence=evidence,
                        bidirectional=relationship_type in ["SIMILAR_TO", "RELATES_TO"],
                        metadata={
                            "extraction_method": "llm",
                            "model": "claude-sonnet-4-5",
                            "chunk_id": chunk_id
                        }
                    ))

                except Exception as parse_error:
                    logger.warning(f"Failed to parse relationship line: {line}. Error: {parse_error}")
                    continue

            logger.debug(f"Extracted {len(relationships)} LLM relationships from chunk {chunk_id}")

        except Exception as e:
            logger.error(f"LLM relationship extraction failed: {e}")

        return relationships

    def store_relationships(
        self,
        relationships: List[EntityRelationship],
        document_id: str,
        chunk_id: Optional[str] = None
    ) -> List[UUID]:
        """
        Store relationships in the database.

        Args:
            relationships: List of relationships to store
            document_id: Document ID
            chunk_id: Optional chunk ID

        Returns:
            List of stored relationship IDs
        """
        stored_ids = []

        try:
            for rel in relationships:
                # Check if relationship already exists
                check_query = """
                    SELECT id FROM entity_relationships
                    WHERE source_entity_id = :source_id
                    AND target_entity_id = :target_id
                    AND relationship_type = :rel_type
                """

                existing = self.db.execute(
                    text(check_query),
                    {
                        "source_id": rel.source_entity_id,
                        "target_id": rel.target_entity_id,
                        "rel_type": rel.relationship_type
                    }
                ).fetchone()

                if existing:
                    logger.debug(f"Relationship already exists: {rel.relationship_type}")
                    continue

                # Insert new relationship
                query = """
                    INSERT INTO entity_relationships (
                        source_entity_id, target_entity_id, relationship_type,
                        confidence, evidence, bidirectional,
                        chunk_id, document_id, metadata
                    ) VALUES (
                        :source_id, :target_id, :rel_type,
                        :confidence, :evidence, :bidirectional,
                        :chunk_id, :document_id, :metadata
                    ) RETURNING id
                """

                result = self.db.execute(
                    text(query),
                    {
                        "source_id": rel.source_entity_id,
                        "target_id": rel.target_entity_id,
                        "rel_type": rel.relationship_type,
                        "confidence": rel.confidence,
                        "evidence": rel.evidence,
                        "bidirectional": rel.bidirectional,
                        "chunk_id": chunk_id,
                        "document_id": document_id,
                        "metadata": json.dumps(rel.metadata or {})
                    }
                )

                rel_id = result.fetchone()[0]
                stored_ids.append(rel_id)

            self.db.commit()
            logger.info(f"Stored {len(stored_ids)} relationships for document {document_id}")

        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to store relationships: {e}")
            raise

        return stored_ids

    def extract_and_store_chunk_relationships(
        self,
        chunk_id: str,
        chunk_text: str,
        document_id: str,
        use_llm: bool = True
    ) -> int:
        """
        Extract and store all relationships for a chunk.

        Args:
            chunk_id: Chunk ID
            chunk_text: Chunk text content
            document_id: Document ID
            use_llm: Whether to use LLM extraction

        Returns:
            Number of relationships stored
        """
        all_relationships = []

        # Method 1: Co-occurrence based
        co_occur_rels = self.extract_co_occurrence_relationships(
            chunk_id=chunk_id,
            document_id=document_id
        )
        all_relationships.extend(co_occur_rels)

        # Method 2: LLM-based semantic relationships
        if use_llm and self.anthropic_client:
            # Get entities for this chunk
            query = """
                SELECT id, entity_text, entity_type
                FROM document_entities
                WHERE chunk_id = :chunk_id
            """
            result = self.db.execute(text(query), {"chunk_id": chunk_id})
            all_entities_llm = [
                {"id": str(row[0]), "entity_text": row[1], "entity_type": row[2]}
                for row in result.fetchall()
            ]

            # Filter out unwanted entities for LLM
            entities = [
                e for e in all_entities_llm
                if self.should_include_entity(e["entity_text"], e["entity_type"])
            ]

            if len(entities) >= 2:
                llm_rels = self.extract_relationships_with_llm(
                    chunk_text=chunk_text,
                    entities=entities,
                    chunk_id=chunk_id
                )
                all_relationships.extend(llm_rels)
            else:
                logger.debug(f"Chunk {chunk_id}: Only {len(entities)} valid entities for LLM (filtered from {len(all_entities_llm)})")

        # Filter by confidence threshold
        filtered_rels = [
            rel for rel in all_relationships
            if rel.confidence >= settings.min_relationship_confidence
        ]

        logger.info(f"Chunk {chunk_id}: {len(all_relationships)} relationships before filtering, {len(filtered_rels)} after confidence threshold {settings.min_relationship_confidence}")

        # Store relationships
        stored_ids = self.store_relationships(
            relationships=filtered_rels,
            document_id=document_id,
            chunk_id=chunk_id
        )

        return len(stored_ids)

    def get_entity_relationships(
        self,
        entity_id: str,
        relationship_types: Optional[List[str]] = None,
        min_confidence: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all relationships for an entity.

        Args:
            entity_id: Entity ID
            relationship_types: Optional filter for relationship types
            min_confidence: Optional minimum confidence threshold

        Returns:
            List of relationship dictionaries
        """
        try:
            query = """
                SELECT
                    r.id, r.source_entity_id, r.target_entity_id,
                    r.relationship_type, r.confidence, r.evidence,
                    r.bidirectional, r.metadata,
                    e1.entity_text as source_text, e1.entity_type as source_type,
                    e2.entity_text as target_text, e2.entity_type as target_type
                FROM entity_relationships r
                JOIN document_entities e1 ON r.source_entity_id = e1.id
                JOIN document_entities e2 ON r.target_entity_id = e2.id
                WHERE (r.source_entity_id = :entity_id OR r.target_entity_id = :entity_id)
            """

            params = {"entity_id": entity_id}

            if relationship_types:
                query += " AND r.relationship_type = ANY(:rel_types)"
                params["rel_types"] = relationship_types

            if min_confidence is not None:
                query += " AND r.confidence >= :min_conf"
                params["min_conf"] = min_confidence

            query += " ORDER BY r.confidence DESC"

            result = self.db.execute(text(query), params)
            rows = result.fetchall()

            relationships = []
            for row in rows:
                relationships.append({
                    "id": str(row[0]),
                    "source_entity_id": str(row[1]),
                    "target_entity_id": str(row[2]),
                    "relationship_type": row[3],
                    "confidence": row[4],
                    "evidence": row[5],
                    "bidirectional": row[6],
                    "metadata": row[7],
                    "source_text": row[8],
                    "source_type": row[9],
                    "target_text": row[10],
                    "target_type": row[11]
                })

            return relationships

        except Exception as e:
            logger.error(f"Error retrieving entity relationships: {e}")
            return []
