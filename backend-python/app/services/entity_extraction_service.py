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

    def get_entity_statistics(self, document_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Get entity extraction statistics.

        Args:
            document_id: Optional document filter

        Returns:
            Dictionary with statistics
        """
        # This would query the database for statistics
        # Placeholder for now
        return {
            "total_entities": 0,
            "entity_types": {},
            "avg_confidence": 0.0,
            "extraction_methods": {}
        }
