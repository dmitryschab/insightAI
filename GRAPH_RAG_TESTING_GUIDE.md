# Graph RAG Testing Guide

## Overview
Your Graph RAG implementation is now fully functional! This guide shows you how to test all the features.

## Quick Start

### 1. Upload a Document
```bash
curl -X POST http://localhost:8000/api/documents/upload \
  -F "file=@test_graph_rag.txt"
```

**Response:**
```json
{
  "id": "document-uuid",
  "fileName": "test_graph_rag.txt",
  "status": "processed",
  "chunkCount": 3
}
```

### 2. Check Entity Extraction
```bash
curl "http://localhost:8000/api/entities/document/{document_id}" | python -m json.tool
```

**What you'll see:**
- 60-80 entities extracted per document
- Entity types: TECHNOLOGY, CONCEPT, METHODOLOGY, ORG, PERSON, etc.
- Both spaCy NER and Claude Sonnet LLM extraction methods

### 3. View Graph Statistics
```bash
curl http://localhost:8000/api/graph/statistics | python -m json.tool
```

**Example Output:**
```json
{
  "node_count": 25,
  "edge_count": 70,
  "density": 0.23,
  "is_connected": true,
  "connected_components": 1,
  "avg_clustering": 0.70,
  "top_central_nodes": [
    {
      "entity_id": "uuid",
      "entity_text": "Natural Language Processing",
      "centrality": 0.375
    }
  ]
}
```

### 4. Find Entity Relationships
```bash
# Get an entity ID first
ENTITY_ID=$(curl -s "http://localhost:8000/api/entities/document/{document_id}" | \
  python -c "import sys, json; print(json.load(sys.stdin)['entities'][0]['id'])")

# Get relationships for that entity
curl "http://localhost:8000/api/relationships/entity/$ENTITY_ID" | python -m json.tool
```

### 5. Graph Traversal - Find Neighbors
```bash
curl "http://localhost:8000/api/graph/neighbors/$ENTITY_ID?max_hops=2" | python -m json.tool
```

### 6. Hybrid Search with Graph Enhancement
```bash
# With Graph RAG
curl -X POST http://localhost:8000/api/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How does Machine Learning relate to Neural Networks?",
    "use_graph": true,
    "top_k": 5
  }' | python -m json.tool

# Without Graph RAG (for comparison)
curl -X POST http://localhost:8000/api/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How does Machine Learning relate to Neural Networks?",
    "use_graph": false,
    "top_k": 5
  }' | python -m json.tool
```

## Automated Testing Script

Use the provided test script:
```bash
bash test_graph_rag_api.sh
```

This script tests all Graph RAG features automatically.

## What Gets Extracted

### Entity Types

**Standard (spaCy):**
- PERSON: People names
- ORG: Organizations
- GPE: Geopolitical entities
- DATE: Dates
- PRODUCT: Products
- TECHNOLOGY: Tech terms

**Custom (Claude Sonnet LLM):**
- CONCEPT: Abstract concepts
- TECHNOLOGY: Technologies & frameworks
- METHODOLOGY: Methods & algorithms
- SERVICE: Cloud services
- FEATURE: Software features

### Relationship Types

- **MENTIONS**: Entity mentions another
- **DESCRIBES**: Entity describes another
- **RELATES_TO**: General relation
- **CONTAINS**: Containment
- **PART_OF**: Part-whole relationship
- **EXTENDS**: Extension/inheritance
- **USES**: Usage relationship
- **SIMILAR_TO**: Similarity

## Graph RAG Features

### 1. Entity Extraction
- **Multi-method**: spaCy NER + Claude Sonnet LLM
- **Confidence scores**: 0.60 - 1.00
- **Entity linking**: Fuzzy matching to deduplicate entities
- **Metadata**: Extraction method, model used, source position

### 2. Relationship Extraction
- **Co-occurrence detection**: Entities within 100 char window
- **LLM classification**: Claude Sonnet identifies semantic relationships
- **Bidirectional**: Supports bidirectional relationships
- **Evidence tracking**: Stores evidence text for each relationship

### 3. Graph Operations
- **Graph statistics**: Node count, edge count, density, connectivity
- **Centrality analysis**: Find most important entities
- **Pathfinding**: Shortest path between entities
- **Neighbor search**: Find related entities (configurable hops)
- **Community detection**: Louvain & label propagation algorithms

### 4. Hybrid Search
- **Vector search** (0.5 weight): Semantic similarity
- **Graph search** (0.3 weight): Graph traversal from query entities
- **Keyword search** (0.2 weight): BM25-like full-text search
- **Score fusion**: Combined ranking

## Performance Metrics

Based on the test document (1,946 bytes, 3 chunks):

- **Entity Extraction**: ~70 entities in 15-20 seconds
- **Relationship Extraction**: ~80 relationships in 10-15 seconds
- **Total Processing Time**: ~30-40 seconds
- **Graph Construction**: < 500ms
- **Search Query**: < 2 seconds

## Configuration

Edit `backend-python/app/config.py`:

```python
# Feature toggles
enable_graph_rag = True
enable_entity_extraction = True
use_llm_entity_fallback = True

# Models
spacy_model = "en_core_web_lg"

# Extraction settings
entity_similarity_threshold = 0.85
min_relationship_confidence = 0.6

# Retrieval weights
hybrid_vector_weight = 0.5
hybrid_graph_weight = 0.3
hybrid_keyword_weight = 0.2

# Graph settings
max_graph_traversal_depth = 3
community_detection_algorithm = "louvain"
```

## Troubleshooting

### No Entities Extracted
**Solution**: Ensure spaCy model is installed:
```bash
docker exec insightai-backend-python python -m spacy download en_core_web_lg
```

### No Relationships Found
**Check:**
1. Entities exist: `curl http://localhost:8000/api/entities/statistics`
2. Backend logs: `docker logs insightai-backend-python | tail -100`
3. LLM API key is set in `.env`: `ANTHROPIC_API_KEY=...`

### Graph Statistics Empty
**Solution**: Upload a document to trigger graph building:
```bash
curl -X POST http://localhost:8000/api/documents/upload -F "file=@test_graph_rag.txt"
```

### Slow Processing
**Optimization:**
- Set `use_llm_entity_fallback=False` to disable Claude fallback
- Reduce `max_graph_traversal_depth` if graph is very large
- Use smaller documents for testing

## Next Steps

1. **Test with real documents**: Upload PDFs, docs about your domain
2. **Tune weights**: Adjust hybrid search weights in config
3. **Community detection**: Test Louvain vs label propagation
4. **Export graph**: Use graph statistics to visualize in tools like Gephi
5. **Agent integration**: Use graph-aware tools in your AI agent

## API Endpoints Reference

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/documents/upload` | POST | Upload document & extract entities/relationships |
| `/api/entities/document/{id}` | GET | Get all entities for a document |
| `/api/entities/statistics` | GET | Get entity statistics |
| `/api/relationships/entity/{id}` | GET | Get relationships for an entity |
| `/api/graph/statistics` | GET | Get graph metrics |
| `/api/graph/neighbors/{id}` | GET | Find related entities |
| `/api/graph/path/{source}/{target}` | GET | Find shortest path |
| `/api/graph/communities` | POST | Run community detection |
| `/api/search` | POST | Hybrid search with optional graph enhancement |

## Success Criteria

✅ **Entity Extraction Working**
- 50+ entities extracted per document
- Multiple entity types (PERSON, ORG, TECHNOLOGY, etc.)
- Confidence scores > 0.80

✅ **Relationship Extraction Working**
- Relationships exist between entities
- Multiple relationship types
- Evidence text captured

✅ **Graph Operations Working**
- Graph statistics return data
- Centrality analysis identifies key entities
- Neighbor search finds related entities

✅ **Hybrid Search Working**
- Returns relevant results
- Graph enhancement provides additional context
- Response time < 2 seconds

## Support

If you encounter issues:
1. Check backend logs: `docker logs insightai-backend-python`
2. Verify services running: `docker compose ps`
3. Test individual endpoints with curl
4. Review this guide and configuration settings
