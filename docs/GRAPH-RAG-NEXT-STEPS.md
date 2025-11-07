# Graph RAG Implementation - Next Steps

## ✅ Completed

1. **Branch Created**: `feature/graph-rag-implementation`
2. **Comprehensive Documentation**: `docs/GRAPH-RAG-IMPLEMENTATION.md` (full implementation plan)
3. **Database Schema**: `backend-python/migrations/001_add_graph_tables.sql`
   - Tables: document_entities, entity_relationships, document_relationships, entity_communities, graph_statistics
   - Indexes optimized for graph traversal
   - Helper views for common queries
4. **Entity Extraction Service** (partial): `backend-python/app/services/entity_extraction_service.py`
   - spaCy NER integration
   - Claude Sonnet LLM fallback
   - Pattern matching for emails, URLs, phones
   - Entity deduplication

## 🚧 To Do Next

### 1. Complete Entity Extraction Service
- [ ] Add database integration (store extracted entities)
- [ ] Test with sample documents
- [ ] Optimize batch processing

### 2. Integrate Entity Extraction into Document Processing
File: `backend-python/app/services/document_processor.py`
```python
# After chunking, add:
from app.services.entity_extraction_service import EntityExtractionService

entity_service = EntityExtractionService(db)
entities = entity_service.extract_entities(chunk_text, chunk_id, document_id)
# Store entities in database
```

### 3. Implement Relationship Extraction Service
File: `backend-python/app/services/relationship_extraction_service.py`
- Co-occurrence based relationships
- Claude Sonnet for relationship classification
- Confidence scoring

### 4. Build Graph Builder Service
File: `backend-python/app/services/graph_builder_service.py`
- NetworkX graph construction
- Path finding algorithms
- Community detection (Louvain)

### 5. Implement Hybrid Retrieval
File: `backend-python/app/services/hybrid_retrieval_service.py`
- Combine vector + graph + keyword search
- Score fusion and ranking

### 6. Enhanced Agent Tools
File: `backend-python/app/services/agent_service.py`
- `find_related_entities`
- `find_entity_mentions_across_documents`
- `find_related_documents`
- `hybrid_search_documents`

### 7. API Endpoints
File: `backend-python/app/routers/entities.py` (new)
File: `backend-python/app/routers/graph.py` (new)
- Entity management endpoints
- Graph query endpoints

### 8. Update Requirements
```bash
pip install spacy anthropic rapidfuzz networkx python-louvain
python -m spacy download en_core_web_lg
```

### 9. Run Database Migration
```bash
psql -h localhost -U insightai_user -d insightai -f backend-python/migrations/001_add_graph_tables.sql
```

### 10. Test & Validate
- Entity extraction accuracy (target: F1 > 0.85)
- Relationship detection quality
- Hybrid retrieval improvement (target: 20%+ better)

## 📋 Quick Implementation Order

**Phase 1** (Core Foundation - 1 week):
1. Complete entity extraction service with DB integration
2. Integrate into document processor
3. Test on sample documents
4. Run database migration

**Phase 2** (Relationships - 1 week):
5. Implement relationship extraction service
6. Build graph from relationships
7. Test graph construction

**Phase 3** (Retrieval - 1 week):
8. Implement hybrid retrieval service
9. Add graph tools to agent
10. Test retrieval quality

**Phase 4** (API & Polish - 3-5 days):
11. Create API endpoints
12. Frontend integration (optional)
13. Performance optimization

## 🔧 Configuration Needed

Add to `backend-python/app/config.py`:
```python
# Graph RAG Settings
enable_graph_rag: bool = True
enable_entity_extraction: bool = True
spacy_model: str = "en_core_web_lg"
use_llm_entity_fallback: bool = True
entity_similarity_threshold: float = 0.85
hybrid_vector_weight: float = 0.6
hybrid_graph_weight: float = 0.3
```

## 🎯 Success Metrics

- Entity extraction F1 score > 0.85
- Relationship precision > 0.80
- Hybrid retrieval 20%+ improvement over vector-only
- Search latency < 2s
- No performance degradation for existing features

## 📚 Reference

Full details: `docs/GRAPH-RAG-IMPLEMENTATION.md`

**Current Branch**: `feature/graph-rag-implementation`
**Commits**: 3 (documentation + schema + entity service start)

Continue in new Claude Code chat by checking out this branch and following the steps above.
