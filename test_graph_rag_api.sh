#!/bin/bash

# Graph RAG API Testing Script

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  Graph RAG Testing Script${NC}"
echo -e "${BLUE}========================================${NC}\n"

# Store the document ID
DOC_ID="c9aa7a96-5f23-43ce-b007-aa2c502eb0d2"

# Test 1: Entity Statistics for Document
echo -e "${GREEN}[1] Entity Statistics for Document${NC}"
curl -s "http://localhost:8000/api/entities/document/$DOC_ID" | python -m json.tool | head -30
echo -e "\n"

# Test 2: Get a sample entity ID
echo -e "${GREEN}[2] Getting sample entity ID...${NC}"
ENTITY_ID=$(curl -s "http://localhost:8000/api/entities/document/$DOC_ID" | python -c "import sys, json; data = json.load(sys.stdin); print(data['entities'][0]['id'] if data.get('entities') else '')" 2>/dev/null)
echo "Entity ID: $ENTITY_ID"
echo -e "\n"

# Test 3: Get relationships for entity
if [ ! -z "$ENTITY_ID" ]; then
    echo -e "${GREEN}[3] Relationships for Entity${NC}"
    curl -s "http://localhost:8000/api/relationships/entity/$ENTITY_ID" | python -m json.tool
    echo -e "\n"
fi

# Test 4: Graph Statistics
echo -e "${GREEN}[4] Graph Statistics${NC}"
curl -s "http://localhost:8000/api/graph/statistics" | python -m json.tool
echo -e "\n"

# Test 5: Find neighbors (if we have an entity)
if [ ! -z "$ENTITY_ID" ]; then
    echo -e "${GREEN}[5] Find Neighbors (2 hops)${NC}"
    curl -s "http://localhost:8000/api/graph/neighbors/$ENTITY_ID?max_hops=2" | python -m json.tool
    echo -e "\n"
fi

# Test 6: Hybrid Search
echo -e "${GREEN}[6] Hybrid Search with Graph RAG${NC}"
curl -s -X POST "http://localhost:8000/api/search" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How does Machine Learning relate to Neural Networks?",
    "use_graph": true,
    "top_k": 5
  }' | python -m json.tool | head -50
echo -e "\n"

# Test 7: Search without Graph RAG for comparison
echo -e "${GREEN}[7] Search WITHOUT Graph RAG (for comparison)${NC}"
curl -s -X POST "http://localhost:8000/api/search" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How does Machine Learning relate to Neural Networks?",
    "use_graph": false,
    "top_k": 5
  }' | python -m json.tool | head -50
echo -e "\n"

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  Testing Complete!${NC}"
echo -e "${BLUE}========================================${NC}"
