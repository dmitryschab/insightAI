"""
Entity Extraction Service for Graph RAG

Extracts entities from text using spaCy NER with Claude Sonnet LLM fallback
for domain-specific entities.
"""

import logging
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from uuid import UUID
import re

try:
    import spacy
    from spacy.tokens import Doc
    SPACY_AVAILABLE = True
except ImportError:
    SPACY_AVAILABLE = False
    logging.warning("spaCy not available. Install with: pip install spacy && python -m spacy download en_core_web_lg")

from anthropic import Anthropic
from rapidfuzz import fuzz
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.config import settings

logger = logging.getLogger(__name__)


@dataclass
class Entity:
    """Represents an extracted entity."""
    text: str
    type: str
    start_pos: int
    end_pos: int
    confidence: float
    metadata: Dict[str, Any]
    canonical_id: Optional[str] = None


class EntityExtractionService:
    """
    Service for extracting entities from text using multiple methods.

    Methods:
    1. spaCy NER for standard entities (PERSON, ORG, GPE, DATE, etc.)
    2. Claude Sonnet for domain-specific entities
    3. Pattern matching for specific formats (emails, URLs, etc.)
    """

    # Standard spaCy entity types
    STANDARD_ENTITY_TYPES = {
        "PERSON", "ORG", "GPE", "LOC", "PRODUCT",
        "DATE", "TIME", "MONEY", "PERCENT", "QUANTITY",
        "CARDINAL", "ORDINAL", "EVENT", "WORK_OF_ART",
        "LAW", "LANGUAGE", "FAC", "NORP"
    }

    # Custom entity types for domain-specific extraction
    CUSTOM_ENTITY_TYPES = {
        "CONCEPT", "TECHNOLOGY", "METHODOLOGY",
        "METRIC", "SERVICE", "FEATURE"
    }

    def __init__(self, db: Session):
        """
        Initialize entity extraction service.

        Args:
            db: Database session
        """
        self.db = db
        self.nlp = None
        self.anthropic_client = None

        # Initialize spaCy
        if SPACY_AVAILABLE:
            try:
                self.nlp = spacy.load(settings.spacy_model)
                logger.info(f"Loaded spaCy model: {settings.spacy_model}")
            except OSError:
                logger.warning(f"spaCy model {settings.spacy_model} not found. "
                             "Install with: python -m spacy download en_core_web_lg")

        # Initialize Claude Sonnet for LLM fallback
        if settings.use_llm_entity_fallback and settings.anthropic_api_key:
            self.anthropic_client = Anthropic(api_key=settings.anthropic_api_key)
            logger.info("Claude Sonnet LLM fallback enabled")

    def extract_entities(
        self,
        text: str,
        chunk_id: str,
        document_id: str,
        use_llm_fallback: bool = True
    ) -> List[Entity]:
        """
        Extract entities from text using spaCy and optional LLM fallback.

        Args:
            text: Text to extract entities from
            chunk_id: Associated chunk ID
            document_id: Associated document ID
            use_llm_fallback: Use Claude Sonnet for additional entities

        Returns:
            List of Entity objects with confidence scores
        """
        entities = []

        # Method 1: spaCy NER
        if self.nlp:
            spacy_entities = self._extract_with_spacy(text)
            entities.extend(spacy_entities)
            logger.debug(f"Extracted {len(spacy_entities)} entities with spaCy")

        # Method 2: Pattern matching for specific formats
        pattern_entities = self._extract_with_patterns(text)
        entities.extend(pattern_entities)
        logger.debug(f"Extracted {len(pattern_entities)} entities with patterns")

        # Method 3: LLM fallback for domain-specific entities
        if use_llm_fallback and self.anthropic_client and settings.enable_entity_extraction:
            try:
                llm_entities = self._extract_with_llm(text)
                entities.extend(llm_entities)
                logger.debug(f"Extracted {len(llm_entities)} entities with LLM")
            except Exception as e:
                logger.error(f"LLM entity extraction failed: {e}")

        # Deduplicate overlapping entities
        entities = self._deduplicate_entities(entities)

        return entities

    def _extract_with_spacy(self, text: str) -> List[Entity]:
        """
        Extract entities using spaCy NER.

        Args:
            text: Input text

        Returns:
            List of Entity objects
        """
        if not self.nlp:
            return []

        doc: Doc = self.nlp(text)
        entities = []

        for ent in doc.ents:
            # Filter by entity type
            if ent.label_ in self.STANDARD_ENTITY_TYPES:
                entity = Entity(
                    text=ent.text,
                    type=ent.label_,
                    start_pos=ent.start_char,
                    end_pos=ent.end_char,
                    confidence=0.85,  # spaCy doesn't provide confidence, use default
                    metadata={
                        "extraction_method": "spacy",
                        "model": settings.spacy_model
                    }
                )
                entities.append(entity)

        return entities

    def _extract_with_patterns(self, text: str) -> List[Entity]:
        """
        Extract entities using regex patterns.

        Args:
            text: Input text

        Returns:
            List of Entity objects
        """
        entities = []

        # Email addresses
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        for match in re.finditer(email_pattern, text):
            entities.append(Entity(
                text=match.group(),
                type="EMAIL",
                start_pos=match.start(),
                end_pos=match.end(),
                confidence=0.95,
                metadata={"extraction_method": "pattern", "pattern_type": "email"}
            ))

        # URLs
        url_pattern = r'https?://(?:www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b(?:[-a-zA-Z0-9()@:%_\+.~#?&/=]*)'
        for match in re.finditer(url_pattern, text):
            entities.append(Entity(
                text=match.group(),
                type="URL",
                start_pos=match.start(),
                end_pos=match.end(),
                confidence=0.95,
                metadata={"extraction_method": "pattern", "pattern_type": "url"}
            ))

        # Phone numbers (simple pattern)
        phone_pattern = r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'
        for match in re.finditer(phone_pattern, text):
            entities.append(Entity(
                text=match.group(),
                type="PHONE",
                start_pos=match.start(),
                end_pos=match.end(),
                confidence=0.85,
                metadata={"extraction_method": "pattern", "pattern_type": "phone"}
            ))

        return entities

    def _extract_with_llm(self, text: str, max_tokens: int = 1024) -> List[Entity]:
        """
        Extract domain-specific entities using Claude Sonnet.

        Args:
            text: Input text
            max_tokens: Maximum tokens for LLM response

        Returns:
            List of Entity objects
        """
        if not self.anthropic_client:
            return []

        # Limit text length for LLM (cost optimization)
        if len(text) > 2000:
            text = text[:2000]

        prompt = f"""Extract domain-specific entities from the following text. Focus on:
- CONCEPT: Important concepts, theories, or ideas
- TECHNOLOGY: Technologies, tools, frameworks, software
- METHODOLOGY: Methods, approaches, techniques, strategies
- METRIC: Performance metrics, KPIs, measurements
- SERVICE: Services, offerings, products (business context)
- FEATURE: Product features, capabilities

Text: "{text}"

Return entities in this exact format:
[Entity Type] Entity Name | Start Position | End Position | Confidence (0.0-1.0)

Example:
[TECHNOLOGY] Machine Learning | 45 | 62 | 0.9
[CONCEPT] Neural Networks | 120 | 135 | 0.85

Only extract entities that clearly fit the categories above. Be precise."""

        try:
            response = self.anthropic_client.messages.create(
                model="claude-sonnet-4-5-20250929",
                max_tokens=max_tokens,
                temperature=0.3,  # Lower temperature for consistent extraction
                messages=[{
                    "role": "user",
                    "content": prompt
                }]
            )

            # Parse LLM response
            entities = []
            response_text = response.content[0].text

            # Parse each line
            for line in response_text.strip().split('\n'):
                line = line.strip()
                if not line or line.startswith('#'):
                    continue

                try:
                    # Format: [TYPE] Name | Start | End | Confidence
                    match = re.match(r'\[(\w+)\]\s+(.+?)\s+\|\s+(\d+)\s+\|\s+(\d+)\s+\|\s+([\d.]+)', line)
                    if match:
                        entity_type, name, start, end, confidence = match.groups()

                        # Validate entity type
                        if entity_type in self.CUSTOM_ENTITY_TYPES:
                            entities.append(Entity(
                                text=name.strip(),
                                type=entity_type,
                                start_pos=int(start),
                                end_pos=int(end),
                                confidence=float(confidence),
                                metadata={
                                    "extraction_method": "llm",
                                    "model": "claude-sonnet-4-5"
                                }
                            ))
                except Exception as e:
                    logger.warning(f"Failed to parse LLM entity line: {line}. Error: {e}")
                    continue

            return entities

        except Exception as e:
            logger.error(f"LLM entity extraction failed: {e}")
            return []

    def _deduplicate_entities(self, entities: List[Entity]) -> List[Entity]:
        """
        Remove duplicate and overlapping entities.

        Strategy:
        1. If entities overlap, keep the one with higher confidence
        2. If same text appears multiple times, consolidate

        Args:
            entities: List of entities to deduplicate

        Returns:
            Deduplicated list of entities
        """
        if not entities:
            return []

        # Sort by start position
        sorted_entities = sorted(entities, key=lambda e: (e.start_pos, -e.confidence))

        deduplicated = []
        last_end = -1

        for entity in sorted_entities:
            # Check for overlap with last accepted entity
            if entity.start_pos >= last_end:
                deduplicated.append(entity)
                last_end = entity.end_pos
            else:
                # Overlapping - only keep if significantly higher confidence
                if deduplicated and entity.confidence > deduplicated[-1].confidence + 0.1:
                    deduplicated[-1] = entity
                    last_end = entity.end_pos

        return deduplicated

    def batch_extract(
        self,
        chunks: List[Tuple[str, str, str]]  # (text, chunk_id, document_id)
    ) -> List[List[Entity]]:
        """
        Extract entities from multiple chunks in batch.

        Args:
            chunks: List of (text, chunk_id, document_id) tuples

        Returns:
            List of entity lists (one per chunk)
        """
        results = []

        for text, chunk_id, document_id in chunks:
            try:
                entities = self.extract_entities(
                    text=text,
                    chunk_id=chunk_id,
                    document_id=document_id,
                    use_llm_fallback=settings.use_llm_entity_fallback
                )
                results.append(entities)
            except Exception as e:
                logger.error(f"Entity extraction failed for chunk {chunk_id}: {e}")
                results.append([])

        return results

    def link_entity(
        self,
        entity: Entity,
        existing_entities: List[Entity],
        threshold: float = 0.85
    ) -> Optional[str]:
        """
        Link an entity mention to an existing canonical entity.

        Uses fuzzy matching to find similar entities.

        Args:
            entity: Entity to link
            existing_entities: List of existing entities
            threshold: Similarity threshold (0.0-1.0)

        Returns:
            Canonical entity ID if match found, None otherwise
        """
        best_match = None
        best_score = 0.0

        for existing in existing_entities:
            # Only compare entities of same type
            if existing.type != entity.type:
                continue

            # Fuzzy string matching
            score = fuzz.ratio(entity.text.lower(), existing.text.lower()) / 100.0

            if score > best_score and score >= threshold:
                best_score = score
                best_match = existing

        if best_match and best_match.canonical_id:
            return best_match.canonical_id

        return None

    def store_entities(
        self,
        entities: List[Entity],
        chunk_id: str,
        document_id: str
    ) -> List[UUID]:
        """
        Store extracted entities in the database.

        Args:
            entities: List of entities to store
            chunk_id: Associated chunk ID
            document_id: Associated document ID

        Returns:
            List of entity IDs that were stored
        """
        stored_ids = []

        try:
            for entity in entities:
                # Check if similar entity already exists (entity linking)
                canonical_id = self._find_canonical_entity(
                    entity_text=entity.text,
                    entity_type=entity.type,
                    document_id=document_id
                )

                # Insert entity
                query = """
                    INSERT INTO document_entities (
                        entity_text, entity_type, document_id, chunk_id,
                        start_position, end_position, confidence,
                        canonical_entity_id, metadata
                    ) VALUES (
                        :entity_text, :entity_type, :document_id, :chunk_id,
                        :start_pos, :end_pos, :confidence,
                        :canonical_id, :metadata
                    ) RETURNING id
                """

                result = self.db.execute(
                    query,
                    {
                        "entity_text": entity.text,
                        "entity_type": entity.type,
                        "document_id": document_id,
                        "chunk_id": chunk_id,
                        "start_pos": entity.start_pos,
                        "end_pos": entity.end_pos,
                        "confidence": entity.confidence,
                        "canonical_id": canonical_id,
                        "metadata": entity.metadata
                    }
                )

                entity_id = result.fetchone()[0]
                stored_ids.append(entity_id)

                logger.debug(f"Stored entity: {entity.text} ({entity.type}) with ID {entity_id}")

            self.db.commit()
            logger.info(f"Stored {len(stored_ids)} entities for chunk {chunk_id}")

        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to store entities: {e}")
            raise

        return stored_ids

    def _find_canonical_entity(
        self,
        entity_text: str,
        entity_type: str,
        document_id: str,
        threshold: float = 0.85
    ) -> Optional[UUID]:
        """
        Find canonical entity ID for deduplication.

        Args:
            entity_text: Entity text to search for
            entity_type: Entity type
            document_id: Current document ID
            threshold: Similarity threshold

        Returns:
            Canonical entity ID if found, None otherwise
        """
        try:
            # Query existing entities of the same type in this document
            query = """
                SELECT id, entity_text, canonical_entity_id
                FROM document_entities
                WHERE entity_type = :entity_type
                AND document_id = :document_id
                ORDER BY created_at DESC
                LIMIT 100
            """

            result = self.db.execute(
                query,
                {"entity_type": entity_type, "document_id": document_id}
            )

            existing = result.fetchall()

            # Find best fuzzy match
            best_match_id = None
            best_score = 0.0

            for row in existing:
                existing_id, existing_text, existing_canonical = row

                # Use fuzzy matching
                score = fuzz.ratio(entity_text.lower(), existing_text.lower()) / 100.0

                if score >= threshold and score > best_score:
                    best_score = score
                    # Use canonical ID if it exists, otherwise use the entity's own ID
                    best_match_id = existing_canonical if existing_canonical else existing_id

            return best_match_id

        except Exception as e:
            logger.error(f"Error finding canonical entity: {e}")
            return None

    def get_entities_by_document(
        self,
        document_id: str,
        entity_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve all entities for a document.

        Args:
            document_id: Document ID
            entity_types: Optional filter for entity types

        Returns:
            List of entity dictionaries
        """
        try:
            query = """
                SELECT
                    id, entity_text, entity_type, chunk_id,
                    start_position, end_position, confidence,
                    canonical_entity_id, metadata, created_at
                FROM document_entities
                WHERE document_id = :document_id
            """

            params = {"document_id": document_id}

            if entity_types:
                query += " AND entity_type = ANY(:entity_types)"
                params["entity_types"] = entity_types

            query += " ORDER BY created_at DESC"

            result = self.db.execute(query, params)
            rows = result.fetchall()

            entities = []
            for row in rows:
                entities.append({
                    "id": str(row[0]),
                    "entity_text": row[1],
                    "entity_type": row[2],
                    "chunk_id": str(row[3]) if row[3] else None,
                    "start_position": row[4],
                    "end_position": row[5],
                    "confidence": row[6],
                    "canonical_entity_id": str(row[7]) if row[7] else None,
                    "metadata": row[8],
                    "created_at": row[9].isoformat() if row[9] else None
                })

            return entities

        except Exception as e:
            logger.error(f"Error retrieving entities: {e}")
            return []

    def get_all_entities(
        self,
        entity_types: Optional[List[str]] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve all entities across all documents.

        Args:
            entity_types: Optional filter for entity types
            limit: Optional limit on number of entities to return

        Returns:
            List of entity dictionaries
        """
        try:
            query = """
                SELECT
                    id, entity_text, entity_type, chunk_id, document_id,
                    start_position, end_position, confidence,
                    canonical_entity_id, metadata, created_at
                FROM document_entities
                WHERE 1=1
            """

            params = {}

            if entity_types:
                query += " AND entity_type = ANY(:entity_types)"
                params["entity_types"] = entity_types

            query += " ORDER BY confidence DESC, created_at DESC"

            if limit:
                query += " LIMIT :limit"
                params["limit"] = limit

            result = self.db.execute(text(query), params)
            rows = result.fetchall()

            entities = []
            for row in rows:
                entities.append({
                    "id": str(row[0]),
                    "entity_text": row[1],
                    "entity_type": row[2],
                    "chunk_id": str(row[3]) if row[3] else None,
                    "document_id": str(row[4]) if row[4] else None,
                    "start_position": row[5],
                    "end_position": row[6],
                    "confidence": row[7],
                    "canonical_entity_id": str(row[8]) if row[8] else None,
                    "metadata": row[9],
                    "created_at": row[10].isoformat() if row[10] else None
                })

            return entities

        except Exception as e:
            logger.error(f"Error retrieving all entities: {e}")
            return []

    def get_entity_statistics(self, document_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Get entity extraction statistics.

        Args:
            document_id: Optional document filter

        Returns:
            Dictionary with statistics
        """
        try:
            if document_id:
                # Statistics for specific document
                query = """
                    SELECT
                        COUNT(*) as total_entities,
                        COUNT(DISTINCT entity_type) as unique_types,
                        AVG(confidence) as avg_confidence,
                        jsonb_object_agg(
                            entity_type,
                            type_count
                        ) as entity_types
                    FROM (
                        SELECT
                            entity_type,
                            confidence,
                            COUNT(*) OVER (PARTITION BY entity_type) as type_count
                        FROM document_entities
                        WHERE document_id = :document_id
                    ) subquery
                    GROUP BY entity_type, type_count, confidence
                """
                result = self.db.execute(query, {"document_id": document_id})
            else:
                # Global statistics
                query = """
                    SELECT
                        COUNT(*) as total_entities,
                        COUNT(DISTINCT entity_type) as unique_types,
                        AVG(confidence) as avg_confidence,
                        jsonb_object_agg(
                            entity_type,
                            type_count
                        ) as entity_types
                    FROM (
                        SELECT
                            entity_type,
                            confidence,
                            COUNT(*) OVER (PARTITION BY entity_type) as type_count
                        FROM document_entities
                    ) subquery
                    GROUP BY entity_type, type_count, confidence
                """
                result = self.db.execute(query)

            row = result.fetchone()

            if row:
                return {
                    "total_entities": row[0] or 0,
                    "unique_types": row[1] or 0,
                    "avg_confidence": float(row[2]) if row[2] else 0.0,
                    "entity_types": row[3] or {}
                }

            return {
                "total_entities": 0,
                "unique_types": 0,
                "avg_confidence": 0.0,
                "entity_types": {}
            }

        except Exception as e:
            logger.error(f"Error getting entity statistics: {e}")
            return {
                "total_entities": 0,
                "unique_types": 0,
                "avg_confidence": 0.0,
                "entity_types": {}
            }

    def extract_and_store(
        self,
        text: str,
        chunk_id: str,
        document_id: str,
        use_llm_fallback: bool = True
    ) -> List[UUID]:
        """
        Extract entities from text and store them in the database.

        Convenience method combining extraction and storage.

        Args:
            text: Text to extract entities from
            chunk_id: Associated chunk ID
            document_id: Associated document ID
            use_llm_fallback: Use Claude Sonnet for additional entities

        Returns:
            List of stored entity IDs
        """
        # Extract entities
        entities = self.extract_entities(
            text=text,
            chunk_id=chunk_id,
            document_id=document_id,
            use_llm_fallback=use_llm_fallback
        )

        # Store in database
        entity_ids = self.store_entities(
            entities=entities,
            chunk_id=chunk_id,
            document_id=document_id
        )

        return entity_ids
