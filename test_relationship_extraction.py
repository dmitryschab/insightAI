#!/usr/bin/env python3
"""
Test relationship extraction for a single chunk
"""
import requests

# Get one chunk with lots of entities
CHUNK_ID = '47e64194-71b3-4a5c-88f9-812414ccdae1'

# Trigger extraction just for one document
response = requests.get(f'http://localhost:8000/api/graphs/document/{CHUNK_ID}')

print(f"Status: {response.status_code}")
print(f"Response: {response.json()}")
