-- Graph RAG Database Migration
-- Version: 1.0
-- Date: 2025-11-07
-- Description: Add entity and relationship tables for Graph RAG implementation

-- ============================================================================
-- 1. ENTITY TABLES
-- ============================================================================

-- Main entity storage table
CREATE TABLE IF NOT EXISTS document_entities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_text TEXT NOT NULL,
    entity_type VARCHAR(50) NOT NULL,  -- PERSON, ORG, LOCATION, CONCEPT, PRODUCT, DATE, MONEY, etc.
    document_id UUID NOT NULL REFERENCES "Documents"("Id") ON DELETE CASCADE,
    chunk_id UUID REFERENCES document_embeddings(id) ON DELETE CASCADE,
    start_position INTEGER,           -- Character offset in chunk
    end_position INTEGER,
    confidence FLOAT NOT NULL DEFAULT 0.0,
    canonical_entity_id UUID,         -- Points to canonical/deduplicated entity
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for entity queries
CREATE INDEX IF NOT EXISTS idx_entities_document ON document_entities(document_id);
CREATE INDEX IF NOT EXISTS idx_entities_chunk ON document_entities(chunk_id);
CREATE INDEX IF NOT EXISTS idx_entities_type ON document_entities(entity_type);
CREATE INDEX IF NOT EXISTS idx_entities_text ON document_entities(entity_text);
CREATE INDEX IF NOT EXISTS idx_entities_canonical ON document_entities(canonical_entity_id);
CREATE INDEX IF NOT EXISTS idx_entities_metadata ON document_entities USING gin(metadata);
CREATE INDEX IF NOT EXISTS idx_entities_created ON document_entities(created_at);

-- Composite index for frequent queries
CREATE INDEX IF NOT EXISTS idx_entities_doc_type ON document_entities(document_id, entity_type);

-- Entity mentions tracking (many mentions to one canonical entity)
CREATE TABLE IF NOT EXISTS entity_mentions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_id UUID NOT NULL REFERENCES document_entities(id) ON DELETE CASCADE,
    chunk_id UUID NOT NULL REFERENCES document_embeddings(id) ON DELETE CASCADE,
    mention_text TEXT NOT NULL,
    context_before TEXT,
    context_after TEXT,
    position_in_chunk INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_mentions_entity ON entity_mentions(entity_id);
CREATE INDEX IF NOT EXISTS idx_mentions_chunk ON entity_mentions(chunk_id);

-- ============================================================================
-- 2. RELATIONSHIP TABLES
-- ============================================================================

-- Entity-to-entity relationships (graph edges)
CREATE TABLE IF NOT EXISTS entity_relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_entity_id UUID NOT NULL REFERENCES document_entities(id) ON DELETE CASCADE,
    target_entity_id UUID NOT NULL REFERENCES document_entities(id) ON DELETE CASCADE,
    relationship_type VARCHAR(100) NOT NULL,  -- MENTIONS, DESCRIBES, CONTRADICTS, EXTENDS, CITES, RELATED_TO, etc.
    chunk_id UUID REFERENCES document_embeddings(id) ON DELETE SET NULL,
    document_id UUID REFERENCES "Documents"("Id") ON DELETE SET NULL,
    confidence FLOAT NOT NULL DEFAULT 0.0,
    evidence TEXT,                    -- Text that supports this relationship
    bidirectional BOOLEAN DEFAULT FALSE,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT no_self_relationship CHECK (source_entity_id != target_entity_id)
);

-- Indexes for graph traversal
CREATE INDEX IF NOT EXISTS idx_relationships_source ON entity_relationships(source_entity_id);
CREATE INDEX IF NOT EXISTS idx_relationships_target ON entity_relationships(target_entity_id);
CREATE INDEX IF NOT EXISTS idx_relationships_type ON entity_relationships(relationship_type);
CREATE INDEX IF NOT EXISTS idx_relationships_document ON entity_relationships(document_id);
CREATE INDEX IF NOT EXISTS idx_relationships_confidence ON entity_relationships(confidence);

-- Composite index for efficient graph traversal queries
CREATE INDEX IF NOT EXISTS idx_relationships_traversal ON entity_relationships(source_entity_id, relationship_type, target_entity_id);
CREATE INDEX IF NOT EXISTS idx_relationships_source_type ON entity_relationships(source_entity_id, relationship_type);

-- Bidirectional relationship index
CREATE INDEX IF NOT EXISTS idx_relationships_bidirectional ON entity_relationships(target_entity_id, relationship_type) WHERE bidirectional = TRUE;

-- Document-level relationships
CREATE TABLE IF NOT EXISTS document_relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_doc_id UUID NOT NULL REFERENCES "Documents"("Id") ON DELETE CASCADE,
    target_doc_id UUID NOT NULL REFERENCES "Documents"("Id") ON DELETE CASCADE,
    relationship_type VARCHAR(100) NOT NULL,  -- REFERENCES, EXTENDS, CONTRADICTS, RELATED_TO, etc.
    shared_entities_count INTEGER DEFAULT 0,
    overlap_score FLOAT,              -- 0.0 to 1.0
    confidence FLOAT NOT NULL DEFAULT 0.0,
    evidence_chunk_ids UUID[],        -- Chunks that provide evidence
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT no_self_doc_relationship CHECK (source_doc_id != target_doc_id),
    CONSTRAINT unique_doc_relationship UNIQUE (source_doc_id, target_doc_id, relationship_type)
);

CREATE INDEX IF NOT EXISTS idx_doc_relationships_source ON document_relationships(source_doc_id);
CREATE INDEX IF NOT EXISTS idx_doc_relationships_target ON document_relationships(target_doc_id);
CREATE INDEX IF NOT EXISTS idx_doc_relationships_type ON document_relationships(relationship_type);
CREATE INDEX IF NOT EXISTS idx_doc_relationships_confidence ON document_relationships(confidence);

-- ============================================================================
-- 3. GRAPH METADATA TABLES
-- ============================================================================

-- Entity communities (for community detection algorithms)
CREATE TABLE IF NOT EXISTS entity_communities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_id UUID NOT NULL REFERENCES document_entities(id) ON DELETE CASCADE,
    community_id INTEGER NOT NULL,
    community_label TEXT,
    hierarchy_level INTEGER DEFAULT 0,
    confidence FLOAT,
    algorithm VARCHAR(50),            -- 'louvain', 'leiden', 'label_propagation'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_communities_entity ON entity_communities(entity_id);
CREATE INDEX IF NOT EXISTS idx_communities_community ON entity_communities(community_id);
CREATE INDEX IF NOT EXISTS idx_communities_level ON entity_communities(hierarchy_level);
CREATE INDEX IF NOT EXISTS idx_communities_algorithm ON entity_communities(algorithm);

-- ============================================================================
-- 4. STATISTICS AND METADATA
-- ============================================================================

-- Graph statistics table (for caching and monitoring)
CREATE TABLE IF NOT EXISTS graph_statistics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    statistic_type VARCHAR(100) NOT NULL,  -- 'entity_count', 'relationship_count', 'graph_density', etc.
    statistic_value JSONB NOT NULL,
    calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_graph_stats_type ON graph_statistics(statistic_type);
CREATE INDEX IF NOT EXISTS idx_graph_stats_calculated ON graph_statistics(calculated_at);

-- ============================================================================
-- 5. HELPER FUNCTIONS
-- ============================================================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Trigger for document_entities
CREATE TRIGGER update_document_entities_updated_at BEFORE UPDATE ON document_entities
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Trigger for entity_communities
CREATE TRIGGER update_entity_communities_updated_at BEFORE UPDATE ON entity_communities
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- 6. VIEWS FOR COMMON QUERIES
-- ============================================================================

-- View for entity statistics per document
CREATE OR REPLACE VIEW document_entity_stats AS
SELECT
    d."Id" as document_id,
    d."FileName" as document_name,
    COUNT(DISTINCT e.id) as total_entities,
    COUNT(DISTINCT e.entity_type) as unique_entity_types,
    jsonb_object_agg(e.entity_type, type_counts.count) as entity_type_distribution
FROM "Documents" d
LEFT JOIN document_entities e ON d."Id" = e.document_id
LEFT JOIN LATERAL (
    SELECT entity_type, COUNT(*) as count
    FROM document_entities
    WHERE document_id = d."Id"
    GROUP BY entity_type
) type_counts ON TRUE
GROUP BY d."Id", d."FileName";

-- View for relationship statistics
CREATE OR REPLACE VIEW relationship_stats AS
SELECT
    relationship_type,
    COUNT(*) as count,
    AVG(confidence) as avg_confidence,
    MIN(confidence) as min_confidence,
    MAX(confidence) as max_confidence
FROM entity_relationships
GROUP BY relationship_type;

-- View for most connected entities (graph hubs)
CREATE OR REPLACE VIEW entity_connectivity AS
SELECT
    e.id as entity_id,
    e.entity_text,
    e.entity_type,
    COUNT(DISTINCT r_out.id) as outgoing_relationships,
    COUNT(DISTINCT r_in.id) as incoming_relationships,
    COUNT(DISTINCT r_out.id) + COUNT(DISTINCT r_in.id) as total_connections
FROM document_entities e
LEFT JOIN entity_relationships r_out ON e.id = r_out.source_entity_id
LEFT JOIN entity_relationships r_in ON e.id = r_in.target_entity_id
GROUP BY e.id, e.entity_text, e.entity_type
ORDER BY total_connections DESC;

-- ============================================================================
-- 7. COMMENTS AND DOCUMENTATION
-- ============================================================================

COMMENT ON TABLE document_entities IS 'Stores all extracted entities from documents with metadata and confidence scores';
COMMENT ON TABLE entity_relationships IS 'Graph edges representing relationships between entities';
COMMENT ON TABLE document_relationships IS 'Document-level relationships based on shared entities and content overlap';
COMMENT ON TABLE entity_communities IS 'Community detection results for clustering related entities';
COMMENT ON TABLE graph_statistics IS 'Cached graph statistics for monitoring and optimization';

COMMENT ON COLUMN document_entities.canonical_entity_id IS 'Points to the canonical entity if this is a duplicate/mention of another entity';
COMMENT ON COLUMN entity_relationships.bidirectional IS 'If true, the relationship applies in both directions';
COMMENT ON COLUMN entity_relationships.evidence IS 'Text snippet that supports this relationship';

-- ============================================================================
-- 8. GRANT PERMISSIONS (if needed)
-- ============================================================================

-- Grant permissions to application user (adjust as needed)
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO insightai_user;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO insightai_user;

-- ============================================================================
-- Migration Complete
-- ============================================================================

-- Log migration completion
INSERT INTO graph_statistics (statistic_type, statistic_value)
VALUES (
    'migration_applied',
    jsonb_build_object(
        'version', '001',
        'name', 'add_graph_tables',
        'applied_at', CURRENT_TIMESTAMP
    )
);
