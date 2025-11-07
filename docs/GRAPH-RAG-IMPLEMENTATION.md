# Graph RAG Implementation Plan for InsightAI

**Version:** 1.0
**Date:** 2025-11-07
**Author:** InsightAI Development Team
**Status:** In Progress

---

## Executive Summary

This document outlines the implementation of **Graph RAG** (Retrieval-Augmented Generation with Knowledge Graphs) in InsightAI to enhance multi-document context retrieval and enable business intelligence across document collections.

**Current State:** Vector-only RAG with semantic search
**Target State:** Hybrid Graph RAG with entity linking, relationship extraction, and multi-hop reasoning

**Benefits:**
- Improved context retrieval across multiple documents
- Entity-aware search and cross-document entity tracking
- Relationship-based reasoning for complex business queries
- Better handling of "compare X and Y" type questions
- Citation paths through knowledge graphs

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Database Schema](#database-schema)
3. [Service Layer Design](#service-layer-design)
4. [API Endpoints](#api-endpoints)
5. [Agent Enhancement](#agent-enhancement)
6. [Parallel Work Breakdown](#parallel-work-breakdown)
7. [Testing Strategy](#testing-strategy)
8. [Deployment Plan](#deployment-plan)
9. [Success Metrics](#success-metrics)

---

## 1. Architecture Overview

### Current RAG Pipeline

```
Document Upload → Chunking → Embedding → Vector Storage (pgvector)
                                              ↓
User Query → Query Embedding → Vector Search → Context → LLM → Answer
```

### Enhanced Graph RAG Pipeline

```
Document Upload → Chunking → Embedding → Vector Storage
                     ↓
                Entity Extraction → Entity Storage
                     ↓
                Relationship Extraction → Knowledge Graph
                                              ↓
User Query → Entity Detection → [Vector Search] + [Graph Traversal]
                                              ↓
                                    Hybrid Retrieval → Context Fusion
                                              ↓
                              Agent with Graph Tools → Answer with Path Citations
```

### Key Components

1. **Entity Extraction Service**: Extract entities (PERSON, ORG, LOCATION, CONCEPT, etc.) from document chunks
2. **Relationship Extraction Service**: Identify relationships between entities
3. **Graph Builder Service**: Construct and maintain knowledge graph
4. **Hybrid Retrieval Service**: Combine vector + graph + keyword search
5. **Graph-Aware Agent**: Enhanced LangChain agent with graph traversal tools

---

## 2. Database Schema

### 2.1 Entity Tables

#### `document_entities`
Stores all extracted entities from documents.

```sql
CREATE TABLE document_entities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_text TEXT NOT NULL,
    entity_type VARCHAR(50) NOT NULL,  -- PERSON, ORG, LOCATION, CONCEPT, PRODUCT, DATE, MONEY, etc.
    document_id UUID NOT NULL REFERENCES "Documents"("Id") ON DELETE CASCADE,
    chunk_id UUID REFERENCES document_embeddings(id) ON DELETE CASCADE,
    start_position INTEGER,           -- Character offset in chunk
    end_position INTEGER,
    confidence FLOAT NOT NULL DEFAULT 0.0,
    canonical_entity_id UUID,         -- Points to canonical/deduplicated entity
    metadata JSONB,                   -- Additional metadata: aliases, context, etc.
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_entities_document ON document_entities(document_id);
CREATE INDEX idx_entities_chunk ON document_entities(chunk_id);
CREATE INDEX idx_entities_type ON document_entities(entity_type);
CREATE INDEX idx_entities_text ON document_entities(entity_text);
CREATE INDEX idx_entities_canonical ON document_entities(canonical_entity_id);
CREATE INDEX idx_entities_metadata ON document_entities USING gin(metadata);
```

**Metadata Structure:**
```json
{
    "aliases": ["IBM", "International Business Machines"],
    "context_window": "...surrounding text...",
    "extraction_method": "spacy" | "llm",
    "linked_entity_uri": "https://wikidata.org/entity/Q37156"
}
```

#### `entity_mentions`
Tracks individual mentions of entities (supporting many-to-one relationship with canonical entities).

```sql
CREATE TABLE entity_mentions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_id UUID NOT NULL REFERENCES document_entities(id) ON DELETE CASCADE,
    chunk_id UUID NOT NULL REFERENCES document_embeddings(id) ON DELETE CASCADE,
    mention_text TEXT NOT NULL,
    context_before TEXT,
    context_after TEXT,
    position_in_chunk INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_mentions_entity ON entity_mentions(entity_id);
CREATE INDEX idx_mentions_chunk ON entity_mentions(chunk_id);
```

### 2.2 Relationship Tables

#### `entity_relationships`
Stores relationships between entities (graph edges).

```sql
CREATE TABLE entity_relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_entity_id UUID NOT NULL REFERENCES document_entities(id) ON DELETE CASCADE,
    target_entity_id UUID NOT NULL REFERENCES document_entities(id) ON DELETE CASCADE,
    relationship_type VARCHAR(100) NOT NULL,  -- MENTIONS, DESCRIBES, CONTRADICTS, EXTENDS, CITES, RELATED_TO, etc.
    chunk_id UUID REFERENCES document_embeddings(id),
    document_id UUID REFERENCES "Documents"("Id"),
    confidence FLOAT NOT NULL DEFAULT 0.0,
    evidence TEXT,                    -- Text that supports this relationship
    bidirectional BOOLEAN DEFAULT FALSE,
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_relationships_source ON entity_relationships(source_entity_id);
CREATE INDEX idx_relationships_target ON entity_relationships(target_entity_id);
CREATE INDEX idx_relationships_type ON entity_relationships(relationship_type);
CREATE INDEX idx_relationships_document ON entity_relationships(document_id);
CREATE INDEX idx_relationships_confidence ON entity_relationships(confidence);

-- Composite index for graph traversal
CREATE INDEX idx_relationships_traversal ON entity_relationships(source_entity_id, relationship_type, target_entity_id);
```

**Relationship Types:**
- `MENTIONS`: Entity A mentions entity B
- `DESCRIBES`: Entity A describes entity B
- `CONTRADICTS`: Entity A contradicts entity B
- `EXTENDS`: Entity A extends/builds upon entity B
- `CITES`: Entity A cites entity B
- `RELATED_TO`: Generic relationship
- `PART_OF`: Entity A is part of entity B
- `LOCATED_IN`: Entity A is located in entity B
- `WORKS_FOR`: Person A works for organization B
- Custom domain-specific relationships

#### `document_relationships`
Document-level relationships based on shared entities and content.

```sql
CREATE TABLE document_relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_doc_id UUID NOT NULL REFERENCES "Documents"("Id") ON DELETE CASCADE,
    target_doc_id UUID NOT NULL REFERENCES "Documents"("Id") ON DELETE CASCADE,
    relationship_type VARCHAR(100) NOT NULL,
    shared_entities_count INTEGER DEFAULT 0,
    overlap_score FLOAT,              -- 0.0 to 1.0
    confidence FLOAT NOT NULL DEFAULT 0.0,
    evidence_chunk_ids UUID[],        -- Chunks that provide evidence
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT no_self_relationship CHECK (source_doc_id != target_doc_id),
    CONSTRAINT unique_doc_relationship UNIQUE (source_doc_id, target_doc_id, relationship_type)
);

CREATE INDEX idx_doc_relationships_source ON document_relationships(source_doc_id);
CREATE INDEX idx_doc_relationships_target ON document_relationships(target_doc_id);
CREATE INDEX idx_doc_relationships_type ON document_relationships(relationship_type);
```

### 2.3 Graph Metadata Tables

#### `entity_communities`
For community detection algorithms (Louvain, etc.) - groups of related entities.

```sql
CREATE TABLE entity_communities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_id UUID NOT NULL REFERENCES document_entities(id) ON DELETE CASCADE,
    community_id INTEGER NOT NULL,
    community_label TEXT,
    hierarchy_level INTEGER DEFAULT 0,
    confidence FLOAT,
    algorithm VARCHAR(50),            -- 'louvain', 'leiden', 'label_propagation'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_communities_entity ON entity_communities(entity_id);
CREATE INDEX idx_communities_community ON entity_communities(community_id);
CREATE INDEX idx_communities_level ON entity_communities(hierarchy_level);
```

### 2.4 Enhanced Chunk Metadata

Extend existing `document_embeddings.chunk_metadata` (JSONB) to include:

```json
{
    "page": 5,
    "source": "/path/to/file.pdf",
    "chunk_index": 42,

    // NEW GRAPH METADATA
    "entities": [
        {
            "id": "uuid",
            "text": "machine learning",
            "type": "CONCEPT"
        }
    ],
    "entity_count": 3,
    "relationships": [
        {
            "source_id": "uuid1",
            "target_id": "uuid2",
            "type": "MENTIONS"
        }
    ],
    "section_hierarchy": ["Introduction", "Background", "Methods"],
    "parent_chunk_id": "uuid",
    "related_chunk_ids": ["uuid1", "uuid2"],
    "community_ids": [1, 5, 12]
}
```

---

## 3. Service Layer Design

### 3.1 Entity Extraction Service

**File:** `backend-python/app/services/entity_extraction_service.py`

**Interface:**
```python
class EntityExtractionService:
    """Extract entities from text using spaCy and LLM fallback."""

    def extract_entities(
        self,
        text: str,
        chunk_id: str,
        document_id: str,
        use_llm_fallback: bool = True
    ) -> List[EntityExtraction]:
        """
        Extract entities from text.

        Args:
            text: Text to extract from
            chunk_id: Associated chunk ID
            document_id: Associated document ID
            use_llm_fallback: Use Claude Sonnet for domain-specific entities

        Returns:
            List of EntityExtraction objects with confidence scores
        """
        pass

    def batch_extract(
        self,
        chunks: List[Tuple[str, str, str]]  # (text, chunk_id, document_id)
    ) -> List[List[EntityExtraction]]:
        """Batch entity extraction for performance."""
        pass

    def deduplicate_entities(
        self,
        entities: List[EntityExtraction]
    ) -> List[EntityExtraction]:
        """Deduplicate and link entity mentions."""
        pass
```

**Dependencies:**
- spaCy (`en_core_web_lg` model)
- Claude Sonnet API (via Anthropic SDK)
- Fuzzy matching (rapidfuzz)

**Entity Types Supported:**
- Standard NER: PERSON, ORG, GPE (location), DATE, TIME, MONEY, PERCENT, CARDINAL, ORDINAL
- Custom: CONCEPT, PRODUCT, SERVICE, TECHNOLOGY, METHODOLOGY, METRIC

**Extraction Strategy:**
1. **Primary:** spaCy NER (fast, accurate for standard entities)
2. **Fallback:** Claude Sonnet prompt for domain-specific entities
3. **Confidence:** Combine model confidence + heuristics

### 3.2 Relationship Extraction Service

**File:** `backend-python/app/services/relationship_extraction_service.py`

**Interface:**
```python
class RelationshipExtractionService:
    """Extract relationships between entities."""

    def extract_relationships(
        self,
        chunk_text: str,
        entities: List[Entity],
        chunk_id: str,
        document_id: str
    ) -> List[Relationship]:
        """
        Extract relationships between co-occurring entities in chunk.

        Args:
            chunk_text: Chunk text
            entities: Entities found in chunk
            chunk_id: Chunk identifier
            document_id: Document identifier

        Returns:
            List of Relationship objects with types and confidence
        """
        pass

    def extract_with_llm(
        self,
        entity1: Entity,
        entity2: Entity,
        context: str
    ) -> Optional[Relationship]:
        """Use Claude Sonnet to classify relationship between entities."""
        pass

    def detect_document_relationships(
        self,
        doc1_id: str,
        doc2_id: str
    ) -> Optional[DocumentRelationship]:
        """Detect relationships between documents based on shared entities."""
        pass
```

**Relationship Detection Methods:**
1. **Pattern Matching:** Regex patterns for common relationships
2. **Co-occurrence:** Entities appearing together suggest relationships
3. **LLM Classification:** Claude Sonnet for complex relationships
4. **Dependency Parsing:** syntactic relationships

**Confidence Scoring:**
```python
confidence = (
    pattern_match_score * 0.3 +
    co_occurrence_score * 0.2 +
    llm_confidence * 0.4 +
    syntactic_score * 0.1
)
```

### 3.3 Graph Builder Service

**File:** `backend-python/app/services/graph_builder_service.py`

**Interface:**
```python
class GraphBuilderService:
    """Build and maintain knowledge graph structures."""

    def build_entity_graph(
        self,
        document_id: Optional[str] = None
    ) -> nx.DiGraph:
        """Build NetworkX graph from entity relationships."""
        pass

    def find_shortest_path(
        self,
        entity1_id: str,
        entity2_id: str,
        max_hops: int = 5
    ) -> Optional[List[str]]:
        """Find shortest path between two entities."""
        pass

    def get_neighbors(
        self,
        entity_id: str,
        relationship_types: Optional[List[str]] = None,
        max_depth: int = 1
    ) -> List[Entity]:
        """Get neighboring entities in graph."""
        pass

    def detect_communities(
        self,
        algorithm: str = "louvain"
    ) -> Dict[int, List[str]]:
        """Run community detection on entity graph."""
        pass

    def get_entity_subgraph(
        self,
        entity_id: str,
        radius: int = 2
    ) -> nx.DiGraph:
        """Extract subgraph around an entity."""
        pass
```

**Technologies:**
- NetworkX for graph algorithms
- Louvain/Leiden algorithms for community detection
- A* for path finding

### 3.4 Hybrid Retrieval Service

**File:** `backend-python/app/services/hybrid_retrieval_service.py`

**Interface:**
```python
class HybridRetrievalService:
    """Combine vector, graph, and keyword search."""

    def hybrid_search(
        self,
        query: str,
        top_k: int = 10,
        use_vector: bool = True,
        use_graph: bool = True,
        use_keywords: bool = False,
        weights: Optional[Dict[str, float]] = None
    ) -> List[ScoredChunk]:
        """
        Perform hybrid search across multiple modalities.

        Args:
            query: Search query
            top_k: Number of results
            use_vector: Include vector similarity search
            use_graph: Include graph-based retrieval
            use_keywords: Include BM25 keyword search
            weights: Scoring weights (default: {"vector": 0.6, "graph": 0.3, "keywords": 0.1})

        Returns:
            Ranked and deduplicated chunks with combined scores
        """
        pass

    def graph_enhanced_retrieval(
        self,
        query_entities: List[str],
        depth: int = 2
    ) -> List[str]:
        """Retrieve chunks by traversing entity graph from query entities."""
        pass

    def expand_context(
        self,
        chunk_ids: List[str],
        expansion_strategy: str = "graph"
    ) -> List[str]:
        """Expand initial results with related chunks via graph."""
        pass
```

**Hybrid Scoring:**
```python
final_score = (
    vector_similarity * weight_vector +
    graph_relevance * weight_graph +
    keyword_score * weight_keywords
) * recency_boost
```

### 3.5 Entity Linking Service

**File:** `backend-python/app/services/entity_linking_service.py`

**Interface:**
```python
class EntityLinkingService:
    """Link entity mentions to canonical entities."""

    def link_entities(
        self,
        entities: List[Entity]
    ) -> Dict[str, str]:
        """
        Link entity mentions to canonical entity IDs.

        Returns:
            Mapping of entity_id -> canonical_entity_id
        """
        pass

    def find_canonical_entity(
        self,
        entity: Entity,
        threshold: float = 0.85
    ) -> Optional[str]:
        """Find existing canonical entity for a mention."""
        pass

    def merge_entities(
        self,
        entity1_id: str,
        entity2_id: str
    ) -> str:
        """Merge two entities into single canonical entity."""
        pass
```

---

## 4. API Endpoints

### 4.1 Entity Management Endpoints

**File:** `backend-python/app/routers/entities.py`

```python
@router.post("/api/documents/{document_id}/extract-entities")
async def extract_entities_from_document(document_id: str):
    """Trigger entity extraction for a document."""
    pass

@router.get("/api/entities")
async def list_entities(
    document_id: Optional[str] = None,
    entity_type: Optional[str] = None,
    skip: int = 0,
    limit: int = 100
):
    """List entities with filtering."""
    pass

@router.get("/api/entities/{entity_id}")
async def get_entity(entity_id: str):
    """Get entity details including mentions and relationships."""
    pass

@router.get("/api/entities/{entity_id}/mentions")
async def get_entity_mentions(entity_id: str):
    """Get all mentions of an entity across documents."""
    pass

@router.get("/api/entities/{entity_id}/relationships")
async def get_entity_relationships(entity_id: str):
    """Get relationships for an entity."""
    pass

@router.get("/api/entities/{entity_id}/subgraph")
async def get_entity_subgraph(entity_id: str, radius: int = 2):
    """Get subgraph around an entity."""
    pass
```

### 4.2 Enhanced Search Endpoints

**File:** `backend-python/app/routers/search.py` (modifications)

```python
@router.post("/api/search")
async def search_documents(
    request: SearchRequest,
    use_graph: bool = False  # NEW PARAMETER
):
    """Search with optional graph enhancement."""
    if use_graph:
        # Use hybrid retrieval
        results = hybrid_retrieval_service.hybrid_search(...)
    else:
        # Use existing vector search
        results = vector_search(...)
    return results
```

### 4.3 Graph Endpoints

**File:** `backend-python/app/routers/graph.py` (new)

```python
@router.get("/api/graph/statistics")
async def get_graph_statistics():
    """Get graph statistics (node count, edge count, etc.)."""
    pass

@router.post("/api/graph/path")
async def find_entity_path(
    source_entity_id: str,
    target_entity_id: str,
    max_hops: int = 5
):
    """Find path between two entities."""
    pass

@router.get("/api/graph/communities")
async def get_communities():
    """Get detected entity communities."""
    pass

@router.post("/api/graph/visualize")
async def generate_graph_visualization(
    document_id: Optional[str] = None,
    entity_ids: Optional[List[str]] = None
):
    """Generate graph visualization data (nodes, edges for frontend)."""
    pass
```

---

## 5. Agent Enhancement

### 5.1 New Agent Tools

**File:** `backend-python/app/services/agent_service.py` (modifications)

```python
# NEW TOOL 1: Find Related Entities
@tool
def find_related_entities(
    entity_text: str,
    relationship_types: Optional[List[str]] = None,
    max_results: int = 10
) -> str:
    """
    Find entities related to a given entity.

    Args:
        entity_text: Name of entity to search for
        relationship_types: Filter by relationship types (e.g., ["MENTIONS", "DESCRIBES"])
        max_results: Maximum number of related entities to return

    Returns:
        Formatted string with related entities and relationships
    """
    pass

# NEW TOOL 2: Find Entity Mentions
@tool
def find_entity_mentions_across_documents(
    entity_text: str,
    document_ids: Optional[List[str]] = None
) -> str:
    """
    Find all mentions of an entity across documents.

    Args:
        entity_text: Entity to search for
        document_ids: Optional document filters

    Returns:
        Formatted string with all mentions and their contexts
    """
    pass

# NEW TOOL 3: Explore Document Relationships
@tool
def find_related_documents(
    document_id: str,
    relationship_types: Optional[List[str]] = None
) -> str:
    """
    Find documents related to a given document.

    Args:
        document_id: Source document ID
        relationship_types: Filter by types

    Returns:
        Formatted string with related documents and why they're related
    """
    pass

# NEW TOOL 4: Enhanced Search with Graph
@tool
def hybrid_search_documents(
    query: str,
    top_k: int = 5,
    use_graph: bool = True
) -> str:
    """
    Search documents using hybrid retrieval (vector + graph).

    Args:
        query: Search query
        top_k: Number of results
        use_graph: Use graph enhancement

    Returns:
        Formatted search results with citations
    """
    pass

# NEW TOOL 5: Get Entity Context
@tool
def get_entity_full_context(
    entity_text: str,
    include_relationships: bool = True
) -> str:
    """
    Get comprehensive context about an entity.

    Args:
        entity_text: Entity to investigate
        include_relationships: Include related entities

    Returns:
        Detailed entity profile with all mentions and relationships
    """
    pass
```

### 5.2 Updated Agent Prompt

```python
AGENT_SYSTEM_PROMPT = """You are an intelligent document analysis agent with access to a knowledge graph of entities and relationships extracted from documents.

You have access to both vector search AND graph-based tools. Use the graph tools when:
- Users ask about relationships between entities or concepts
- Questions involve multiple documents
- Queries like "compare X and Y", "how does A relate to B"
- Finding all mentions of an entity across documents
- Exploring connections between people, organizations, or concepts

Available Tools:
1. search_documents: Semantic vector search (use for finding content)
2. hybrid_search_documents: Enhanced search with graph traversal (use for complex queries)
3. find_related_entities: Find entities connected in knowledge graph
4. find_entity_mentions_across_documents: Track entity across all documents
5. find_related_documents: Find documents related by shared entities/concepts
6. get_entity_full_context: Get complete profile of an entity
7. list_documents: List available documents
8. get_document_stats: Get collection statistics

CITATION REQUIREMENTS:
- Always cite sources as [Source: filename, Chunk X, Page Y, DocID: id]
- When using graph relationships, cite the relationship path: [Via: Entity A → MENTIONS → Entity B in document X]
- Include confidence scores for extracted relationships when relevant

Think step by step:
1. Identify entities mentioned in the question
2. Determine if this is a single-document or multi-document query
3. Choose appropriate tools (vector search vs. graph search)
4. Synthesize results with proper citations
"""
```

---

## 6. Parallel Work Breakdown

This section defines independent workstreams for multiple developers to work simultaneously.

### Workstream 1: Database & Schema (1 developer)
**Duration:** 2-3 days
**Dependencies:** None

**Tasks:**
1. Create migration file with all table definitions
2. Add indexes
3. Write schema documentation
4. Create sample data for testing
5. Test migrations on dev database

**Deliverables:**
- `backend-python/migrations/add_graph_tables.sql`
- Schema documentation
- Test data fixtures

### Workstream 2: Entity Extraction (1-2 developers)
**Duration:** 3-5 days
**Dependencies:** Workstream 1 (database schema)

**Tasks:**
1. Install spaCy and download models
2. Implement `EntityExtractionService`
3. Implement Claude Sonnet LLM fallback
4. Add confidence scoring
5. Write unit tests
6. Benchmark performance

**Deliverables:**
- `entity_extraction_service.py`
- Unit tests with >85% coverage
- Performance benchmarks

### Workstream 3: Relationship Extraction (1 developer)
**Duration:** 3-5 days
**Dependencies:** Workstream 2 (entity extraction)

**Tasks:**
1. Implement pattern-based relationship detection
2. Implement LLM-based relationship classification
3. Implement `RelationshipExtractionService`
4. Add confidence scoring
5. Write unit tests

**Deliverables:**
- `relationship_extraction_service.py`
- Relationship pattern library
- Unit tests

### Workstream 4: Graph Builder (1 developer)
**Duration:** 3-4 days
**Dependencies:** Workstream 1 (schema), Workstream 3 (relationships)

**Tasks:**
1. Implement `GraphBuilderService`
2. Add NetworkX integration
3. Implement path finding algorithms
4. Implement community detection
5. Write unit tests

**Deliverables:**
- `graph_builder_service.py`
- Graph traversal utilities
- Unit tests

### Workstream 5: Hybrid Retrieval (1 developer)
**Duration:** 4-5 days
**Dependencies:** Workstream 2 (entities), Workstream 4 (graph)

**Tasks:**
1. Implement `HybridRetrievalService`
2. Implement score fusion algorithms
3. Add query entity extraction
4. Optimize performance
5. Write integration tests

**Deliverables:**
- `hybrid_retrieval_service.py`
- Score fusion configuration
- Performance benchmarks

### Workstream 6: Agent Enhancement (1 developer)
**Duration:** 3-4 days
**Dependencies:** Workstream 4 (graph), Workstream 5 (hybrid retrieval)

**Tasks:**
1. Implement new LangChain tools
2. Update agent prompts
3. Add graph-aware citation formatting
4. Write integration tests
5. Test agent decision-making

**Deliverables:**
- Updated `agent_service.py`
- New tool implementations
- Integration tests

### Workstream 7: API Endpoints (1 developer)
**Duration:** 2-3 days
**Dependencies:** Workstream 2-4 (services)

**Tasks:**
1. Create `entities.py` router
2. Create `graph.py` router
3. Update `search.py` for hybrid search
4. Add request/response models
5. Write API tests

**Deliverables:**
- New API routers
- API documentation
- Integration tests

### Workstream 8: Frontend/UI (1 developer, optional)
**Duration:** 5-7 days
**Dependencies:** Workstream 7 (API endpoints)

**Tasks:**
1. Create entity browser component
2. Add graph visualization (D3.js/Cytoscape.js)
3. Add entity highlighting in documents
4. Update search UI for hybrid mode
5. Add relationship explorer

**Deliverables:**
- React components for graph visualization
- Entity management UI
- Updated search interface

### Workstream 9: Testing & QA (1 developer)
**Duration:** 3-5 days (parallel to all workstreams)
**Dependencies:** All workstreams

**Tasks:**
1. Write end-to-end integration tests
2. Create test document suites
3. Validate entity extraction accuracy
4. Test relationship detection quality
5. Benchmark retrieval performance
6. Load testing

**Deliverables:**
- E2E test suite
- Test document library
- Performance reports
- Quality metrics dashboard

---

### Coordination Points

**Week 1:**
- Day 1: Workstream 1 completes schema
- Day 3: Workstream 2 begins entity extraction (depends on schema)

**Week 2:**
- Day 5: Workstream 2 completes entity extraction
- Day 6: Workstream 3 & 4 begin (depend on entities)
- Day 8: Workstream 5 begins (can start with mock data)

**Week 3:**
- Day 10: Workstream 6 begins (agent enhancement)
- Day 12: Workstream 7 begins (API endpoints)

**Week 4:**
- Integration testing
- Documentation
- Deployment prep

---

## 7. Testing Strategy

### 7.1 Unit Tests

**Entity Extraction:**
- Test with sample texts containing various entity types
- Test confidence scoring accuracy
- Test deduplication logic
- Test LLM fallback behavior

**Relationship Extraction:**
- Test pattern matching with known relationships
- Test LLM classification accuracy
- Test confidence scoring
- Test bidirectional relationships

**Graph Builder:**
- Test graph construction from relationships
- Test path finding accuracy
- Test community detection
- Test subgraph extraction

**Hybrid Retrieval:**
- Test score fusion algorithms
- Test retrieval relevance with ground truth
- Test performance (latency)

### 7.2 Integration Tests

**End-to-End Workflows:**
1. Upload document → Extract entities → Build graph → Search → Verify results
2. Multi-document upload → Find relationships → Query across documents
3. Agent conversation with graph tools → Verify citations
4. Document deletion → Verify cascade deletes in graph

**API Integration:**
- Test all new endpoints
- Test error handling
- Test authentication/authorization
- Test rate limiting

### 7.3 Quality Metrics

**Entity Extraction:**
- Precision: % of extracted entities that are correct
- Recall: % of actual entities that were extracted
- F1 Score: Harmonic mean of precision and recall
- **Target:** F1 > 0.85

**Relationship Extraction:**
- Precision: % of extracted relationships that are correct
- Recall: % of actual relationships that were extracted
- **Target:** Precision > 0.80, Recall > 0.70

**Hybrid Retrieval:**
- MRR (Mean Reciprocal Rank): Rank of first relevant result
- NDCG (Normalized Discounted Cumulative Gain): Relevance quality
- **Target:** 20% improvement over vector-only retrieval

**Performance:**
- Entity extraction: < 500ms per chunk
- Relationship extraction: < 1s per chunk
- Hybrid search: < 2s per query
- Graph traversal: < 500ms per query

### 7.4 Test Data

**Sample Documents:**
1. Technical whitepaper (5 pages, 20+ entities)
2. Business contract (10 pages, 30+ entities, person/org relationships)
3. Research paper (15 pages, 50+ entities, citation network)
4. Multi-document set (3 related documents with shared entities)

**Ground Truth:**
- Manually annotated entities
- Manually verified relationships
- Relevance judgments for search queries

---

## 8. Deployment Plan

### 8.1 Phase 1: Foundation (Week 1)
**Deploy:**
- Database schema migrations
- Entity extraction service (disabled by default)

**Validation:**
- Run migration on staging
- Smoke test entity extraction on sample documents

**Rollback Plan:**
- Drop new tables
- Revert service changes

### 8.2 Phase 2: Core Services (Week 2)
**Deploy:**
- Relationship extraction service
- Graph builder service
- Entity API endpoints

**Validation:**
- Test entity extraction on all existing documents
- Verify graph construction
- Test API endpoints

**Rollback Plan:**
- Disable entity extraction in document processor
- Keep tables (data retained)

### 8.3 Phase 3: Hybrid Retrieval (Week 3)
**Deploy:**
- Hybrid retrieval service
- Updated search endpoint with `use_graph` parameter
- Agent graph tools (optional, can be disabled)

**Validation:**
- A/B test hybrid vs. vector-only retrieval
- Monitor search latency
- Collect user feedback

**Rollback Plan:**
- Set `use_graph=False` by default
- Disable graph tools in agent

### 8.4 Phase 4: Full Production (Week 4)
**Deploy:**
- Enable graph features by default
- Launch frontend graph visualization
- Enable all agent tools

**Monitoring:**
- Track entity extraction accuracy
- Monitor hybrid search performance
- Measure user engagement with graph features

### 8.5 Backfill Strategy

**For Existing Documents:**
```python
# Run background job to extract entities from existing documents
async def backfill_entities():
    documents = db.query(Document).filter(Document.status == "processed").all()
    for doc in documents:
        try:
            await extract_and_store_entities(doc.id)
            await extract_relationships(doc.id)
            await update_document_relationships(doc.id)
        except Exception as e:
            logger.error(f"Failed to backfill {doc.id}: {e}")
```

**Execution:**
- Run during off-peak hours
- Process in batches of 10 documents
- Estimated time: 2-3 hours for 100 documents

---

## 9. Success Metrics

### 9.1 Technical Metrics

**Entity Extraction:**
- ✓ F1 score > 0.85
- ✓ Processing time < 500ms per chunk
- ✓ Coverage: 90%+ of documents have extracted entities

**Relationship Detection:**
- ✓ Precision > 0.80
- ✓ Graph density: Avg 3-5 relationships per entity
- ✓ Coverage: 80%+ of entities have at least one relationship

**Hybrid Retrieval:**
- ✓ 20% improvement in retrieval relevance (MRR/NDCG)
- ✓ Search latency < 2s (95th percentile)
- ✓ Citation accuracy: 95%+ of citations are valid

**System Performance:**
- ✓ No regression in existing vector search performance
- ✓ Database query time < 100ms for graph queries
- ✓ API response time < 500ms (excluding LLM calls)

### 9.2 Business Metrics

**User Engagement:**
- ✓ 30% increase in multi-document queries
- ✓ 40% increase in entity-based search usage
- ✓ User satisfaction score > 4/5 for graph features

**Quality Improvements:**
- ✓ 25% reduction in "no results found" queries
- ✓ 50% improvement in cross-document question answering
- ✓ 20% increase in citation usage

**Adoption:**
- ✓ 60%+ of users try graph features within first month
- ✓ 40%+ of queries use hybrid retrieval
- ✓ 10+ active entity/relationship exploration sessions per day

---

## 10. Future Enhancements

### Phase 5 (Future): Advanced Features

**Temporal Graphs:**
- Track entity relationships over time
- Visualize knowledge evolution
- Time-aware retrieval

**External Knowledge Bases:**
- Link entities to Wikidata, DBpedia
- Enrich with external knowledge
- Cross-reference with public datasets

**Multi-Modal Graph:**
- Extract entities from images (OCR + vision models)
- Link text entities to image entities
- Visual relationship extraction

**Advanced Analytics:**
- Entity importance ranking (PageRank)
- Influence analysis
- Anomaly detection in graphs

**Collaborative Filtering:**
- User interaction with entities
- Personalized entity recommendations
- Social graph of document sharing

---

## Appendix A: Technology Stack

**Core Dependencies:**
```
spacy>=3.7.0               # Entity extraction
en-core-web-lg>=3.7.0      # spaCy English model
anthropic>=0.18.0          # Claude Sonnet API
networkx>=3.2.1            # Graph algorithms
python-louvain>=0.16       # Community detection
rapidfuzz>=3.5.0           # Fuzzy matching
sqlalchemy>=2.0.25         # ORM
alembic>=1.13.0            # Database migrations
```

**Optional Dependencies:**
```
neo4j>=5.15.0              # Optional graph database
python-igraph>=0.11.0      # Fast graph algorithms
py2neo>=2021.2.3           # Neo4j Python driver
```

---

## Appendix B: Configuration

**New Settings:**
```python
# backend-python/app/config.py additions

class Settings(BaseSettings):
    # ... existing settings ...

    # Graph RAG Settings
    enable_graph_rag: bool = True
    enable_entity_extraction: bool = True
    entity_extraction_batch_size: int = 50
    use_llm_entity_fallback: bool = True

    # spaCy Model
    spacy_model: str = "en_core_web_lg"

    # Entity Linking
    entity_similarity_threshold: float = 0.85

    # Relationship Extraction
    relationship_confidence_threshold: float = 0.6
    enable_llm_relationship_extraction: bool = True

    # Hybrid Retrieval
    hybrid_vector_weight: float = 0.6
    hybrid_graph_weight: float = 0.3
    hybrid_keyword_weight: float = 0.1

    # Graph Traversal
    max_graph_traversal_depth: int = 3
    max_entities_per_query: int = 10

    # Community Detection
    enable_community_detection: bool = False
    community_detection_algorithm: str = "louvain"  # or "leiden"

    # Performance
    graph_query_timeout_seconds: int = 5
    enable_graph_caching: bool = True
```

---

## Appendix C: Migration Guide

**For Existing Users:**

1. **Data Migration:** Existing documents will have entities extracted via background job
2. **API Compatibility:** All existing endpoints work unchanged
3. **Opt-In:** Graph features are opt-in via `use_graph=True` parameter
4. **Performance:** No impact on existing vector search performance

**Breaking Changes:** None

**Deprecations:** None

---

## Appendix D: Troubleshooting

**Common Issues:**

**Issue:** Entity extraction is slow
**Solution:** Increase batch size, use GPU for spaCy if available

**Issue:** Too many false positive relationships
**Solution:** Increase confidence threshold, tune LLM prompts

**Issue:** Graph queries timeout
**Solution:** Add more indexes, reduce max traversal depth

**Issue:** Memory usage increased
**Solution:** Enable graph caching, limit community detection frequency

---

## Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-11-07 | InsightAI Team | Initial implementation plan |

---

**Document Status:** Ready for Implementation
**Next Review:** After Phase 2 completion
**Contact:** development@insightai.com
