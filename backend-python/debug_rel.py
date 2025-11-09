#!/usr/bin/env python3
"""
Debug script to test relationship extraction logic
"""
import psycopg2

# Connect to database
conn = psycopg2.connect(
    host="localhost",
    port="5432",
    database="insightai",
    user="insightai_user",
    password="insightai_pass"
)

cur = conn.cursor()

# Get a chunk with many entities
chunk_id = '47e64194-71b3-4a5c-88f9-812414ccdae1'

# Get all entities in this chunk
cur.execute("""
    SELECT id, entity_text, entity_type, start_position, end_position
    FROM document_entities
    WHERE chunk_id = %s
    ORDER BY start_position
""", (chunk_id,))

all_entities = cur.fetchall()

print(f"Total entities in chunk: {len(all_entities)}")
for e in all_entities[:10]:
    print(f"  - {e[1]} ({e[2]}) at {e[3]}-{e[4]}")

# Filter function
def should_include_entity(entity_text, entity_type):
    """Filter out unwanted entities (numbers, very short, etc.)."""
    if entity_type in ['CARDINAL', 'ORDINAL', 'QUANTITY', 'PERCENT', 'MONEY']:
        return False
    if entity_text.replace('.', '').replace(',', '').isdigit():
        return False
    if len(entity_text) < 3 and entity_type not in ['ORG', 'PRODUCT']:
        return False
    stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for'}
    if entity_text.lower() in stop_words:
        return False
    return True

# Filter entities
filtered_entities = [
    e for e in all_entities
    if should_include_entity(e[1], e[2])
]

print(f"\nFiltered entities: {len(filtered_entities)}")
for e in filtered_entities[:10]:
    print(f"  - {e[1]} ({e[2]}) at {e[3]}-{e[4]}")

# Find co-occurring entities
relationships = []
window_size = 300

for i, entity1 in enumerate(filtered_entities):
    for entity2 in filtered_entities[i + 1:]:
        e1_id, e1_text, e1_type, e1_start, e1_end = entity1
        e2_id, e2_text, e2_type, e2_start, e2_end = entity2

        if e1_start is None or e2_start is None:
            continue

        distance = abs(e2_start - e1_end)

        if distance <= window_size:
            confidence = max(0.5, 1.0 - (distance / window_size) * 0.4)
            relationships.append({
                'source': e1_text,
                'target': e2_text,
                'distance': distance,
                'confidence': confidence
            })

print(f"\nRelationships found: {len(relationships)}")
for r in relationships[:10]:
    print(f"  - {r['source']} -> {r['target']} (distance={r['distance']}, conf={r['confidence']:.2f})")

# Filter by confidence threshold
min_confidence = 0.3
filtered_rels = [r for r in relationships if r['confidence'] >= min_confidence]

print(f"\nRelationships after confidence filter ({min_confidence}): {len(filtered_rels)}")

conn.close()
