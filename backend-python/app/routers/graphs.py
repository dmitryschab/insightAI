"""
Graph Visualization API Endpoints

Provides REST API for entity-relationship graph visualization with optimized data format for frontend rendering.
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
import logging
from uuid import UUID

from app.database import get_db
from app.services.entity_extraction_service import EntityExtractionService
from app.services.relationship_extraction_service import RelationshipExtractionService
from app.config import settings

router = APIRouter(prefix="/api/graphs", tags=["graphs"])
logger = logging.getLogger(__name__)


def get_color_for_entity_type(entity_type: str) -> str:
    """Get color based on entity type for visualization."""
    color_map = {
        "PERSON": "#FF6B6B",
        "ORGANIZATION": "#4ECDC4",
        "LOCATION": "#45B7D1",
        "DATE": "#FFA07A",
        "EVENT": "#98D8C8",
        "PRODUCT": "#F7DC6F",
        "TECHNOLOGY": "#BB8FCE",
        "CONCEPT": "#85C1E2",
        "PROCESS": "#F8B88B",
        "METRIC": "#A3E4D7",
    }
    return color_map.get(entity_type, "#B3B6B7")


@router.get("/all")
async def get_all_documents_graph(
    entity_types: Optional[List[str]] = Query(None),
    min_confidence: Optional[float] = Query(0.5, description="Minimum relationship confidence"),
    max_nodes: Optional[int] = Query(500, description="Maximum nodes to return"),
    document_ids: Optional[List[str]] = Query(None, description="Filter by specific document IDs"),
    db: Session = Depends(get_db)
):
    """
    Get combined entity-relationship graph across ALL documents.

    Returns a unified knowledge graph showing entities and relationships from all uploaded documents.
    """
    try:
        if not settings.enable_graph_rag:
            raise HTTPException(
                status_code=501,
                detail="Graph RAG features are not enabled"
            )

        entity_service = EntityExtractionService(db)
        relationship_service = RelationshipExtractionService(db)

        # Get all entities across all documents (or filtered by document_ids)
        if document_ids:
            # Get entities for specific documents
            all_entities = []
            for doc_id in document_ids:
                entities = entity_service.get_entities_by_document(
                    document_id=doc_id,
                    entity_types=entity_types
                )
                all_entities.extend(entities)
        else:
            # Get all entities from the database
            # This is a more efficient query if the service supports it
            all_entities = entity_service.get_all_entities(entity_types=entity_types)

        if not all_entities:
            return {
                "nodes": [],
                "edges": [],
                "stats": {
                    "total_entities": 0,
                    "total_relationships": 0,
                    "total_documents": 0,
                    "entity_types": {}
                }
            }

        # Filter out numeric/unwanted entities using same logic as relationship extraction
        def should_include_entity(entity_text: str, entity_type: str) -> bool:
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
            if should_include_entity(e.get("entity_text", ""), e.get("entity_type", ""))
        ]

        if not filtered_entities:
            return {
                "nodes": [],
                "edges": [],
                "stats": {
                    "total_entities": 0,
                    "total_relationships": 0,
                    "total_documents": 0,
                    "entity_types": {}
                }
            }

        # Limit nodes if necessary (keep top ones by importance/frequency)
        if len(filtered_entities) > max_nodes:
            filtered_entities = filtered_entities[:max_nodes]

        # Build nodes
        nodes = []
        entity_map = {}
        entity_types_count = {}
        documents_involved = set()

        for entity in filtered_entities:
            entity_id = str(entity.get("id", ""))
            entity_text = entity.get("entity_text", "Unknown")
            entity_type = entity.get("entity_type", "CONCEPT")
            doc_id = entity.get("document_id")

            if doc_id:
                documents_involved.add(str(doc_id))

            entity_map[entity_id] = entity_text
            entity_types_count[entity_type] = entity_types_count.get(entity_type, 0) + 1

            nodes.append({
                "id": entity_id,
                "label": entity_text,
                "title": f"{entity_text} ({entity_type})",
                "type": entity_type,
                "color": get_color_for_entity_type(entity_type),
                "font": {"size": 12},
                "size": 25,
            })

        # Get all relationships between these entities
        edges = []
        relationships_seen = set()

        for entity in all_entities:
            entity_id = str(entity.get("id", ""))
            relationships = relationship_service.get_entity_relationships(
                entity_id=entity_id,
                min_confidence=min_confidence
            )

            for rel in relationships:
                source_id = str(rel.get("source_entity_id", ""))
                target_id = str(rel.get("target_entity_id", ""))
                rel_type = rel.get("relationship_type", "UNKNOWN")
                confidence = rel.get("confidence", 0.5)
                evidence = rel.get("evidence", "")

                # Avoid duplicate edges
                edge_key = tuple(sorted([source_id, target_id])) + (rel_type,)
                if edge_key in relationships_seen:
                    continue
                relationships_seen.add(edge_key)

                # Only include edges where both entities are in our node set
                if source_id in entity_map and target_id in entity_map:
                    edge_width = min(confidence * 5, 4)
                    edges.append({
                        "from": source_id,
                        "to": target_id,
                        "label": rel_type,
                        "title": f"{rel_type} (Confidence: {confidence:.2f})\n{evidence}",
                        "value": confidence,
                        "width": edge_width,
                        "color": {
                            "color": f"rgba(100, 150, 200, {confidence})",
                        },
                        "font": {"size": 10},
                    })

        return {
            "nodes": nodes,
            "edges": edges,
            "stats": {
                "total_entities": len(nodes),
                "total_relationships": len(edges),
                "total_documents": len(documents_involved),
                "entity_types": entity_types_count,
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting combined graph: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/document/{document_id}")
async def get_document_graph(
    document_id: str,
    entity_types: Optional[List[str]] = Query(None),
    min_confidence: Optional[float] = Query(0.5, description="Minimum relationship confidence"),
    max_nodes: Optional[int] = Query(200, description="Maximum nodes to return"),
    db: Session = Depends(get_db)
):
    """
    Get entity-relationship graph for a specific document.

    Returns nodes and edges in Vis.js format for frontend visualization.
    """
    try:
        if not settings.enable_graph_rag:
            raise HTTPException(
                status_code=501,
                detail="Graph RAG features are not enabled"
            )

        entity_service = EntityExtractionService(db)
        relationship_service = RelationshipExtractionService(db)

        # Get all entities for this document
        entities = entity_service.get_entities_by_document(
            document_id=document_id,
            entity_types=entity_types
        )

        if not entities:
            return {
                "document_id": document_id,
                "nodes": [],
                "edges": [],
                "stats": {
                    "total_entities": 0,
                    "total_relationships": 0,
                    "entity_types": {}
                }
            }

        # Limit nodes if necessary
        if len(entities) > max_nodes:
            # Sort by confidence or frequency, take top ones
            entities = entities[:max_nodes]

        # Build nodes
        nodes = []
        entity_map = {}
        entity_types_count = {}

        for entity in entities:
            entity_id = str(entity.get("id", ""))
            entity_text = entity.get("entity_text", "Unknown")
            entity_type = entity.get("entity_type", "CONCEPT")

            entity_map[entity_id] = entity_text
            entity_types_count[entity_type] = entity_types_count.get(entity_type, 0) + 1

            nodes.append({
                "id": entity_id,
                "label": entity_text,
                "title": f"{entity_text} ({entity_type})",  # Tooltip
                "type": entity_type,
                "color": get_color_for_entity_type(entity_type),
                "font": {"size": 12},
                "size": 25,
            })

        # Get all relationships between these entities
        edges = []
        relationships_seen = set()

        for entity in entities:
            entity_id = str(entity.get("id", ""))
            relationships = relationship_service.get_entity_relationships(
                entity_id=entity_id,
                min_confidence=min_confidence
            )

            for rel in relationships:
                source_id = str(rel.get("source_entity_id", ""))
                target_id = str(rel.get("target_entity_id", ""))
                rel_type = rel.get("relationship_type", "UNKNOWN")
                confidence = rel.get("confidence", 0.5)
                evidence = rel.get("evidence", "")

                # Avoid duplicate edges
                edge_key = tuple(sorted([source_id, target_id])) + (rel_type,)
                if edge_key in relationships_seen:
                    continue
                relationships_seen.add(edge_key)

                # Only include edges where both entities are in our document
                if source_id in entity_map and target_id in entity_map:
                    edge_width = min(confidence * 5, 4)  # Scale confidence to width
                    edges.append({
                        "from": source_id,
                        "to": target_id,
                        "label": rel_type,
                        "title": f"{rel_type} (Confidence: {confidence:.2f})\n{evidence}",
                        "value": confidence,
                        "width": edge_width,
                        "color": {
                            "color": f"rgba(100, 150, 200, {confidence})",  # More transparent for low confidence
                        },
                        "font": {"size": 10},
                    })

        return {
            "document_id": document_id,
            "nodes": nodes,
            "edges": edges,
            "stats": {
                "total_entities": len(nodes),
                "total_relationships": len(edges),
                "entity_types": entity_types_count,
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting graph for document {document_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/document/{document_id}/neighbors")
async def get_entity_neighborhood(
    document_id: str,
    entity_id: str,
    depth: int = Query(2, ge=1, le=4, description="Relationship depth to explore"),
    db: Session = Depends(get_db)
):
    """
    Get neighborhood graph around a specific entity (focused view).
    Returns entity and entities connected to it within specified depth.
    """
    try:
        if not settings.enable_graph_rag:
            raise HTTPException(
                status_code=501,
                detail="Graph RAG features are not enabled"
            )

        relationship_service = RelationshipExtractionService(db)

        # Start with the target entity
        visited_entities = {entity_id}
        entities_to_process = [entity_id]
        all_relationships = []

        # BFS to find entities within depth
        for current_depth in range(depth):
            next_entities = set()

            for current_entity_id in entities_to_process:
                relationships = relationship_service.get_entity_relationships(
                    entity_id=current_entity_id,
                    min_confidence=0.3
                )

                for rel in relationships:
                    all_relationships.append(rel)
                    source_id = str(rel.get("source_entity_id", ""))
                    target_id = str(rel.get("target_entity_id", ""))

                    for new_entity_id in [source_id, target_id]:
                        if new_entity_id not in visited_entities:
                            visited_entities.add(new_entity_id)
                            next_entities.add(new_entity_id)

            entities_to_process = list(next_entities)
            if not entities_to_process:
                break

        # Build nodes from visited entities
        entity_service = EntityExtractionService(db)
        all_entities = entity_service.get_entities_by_document(document_id=document_id)

        entity_map = {str(e.get("id", "")): e for e in all_entities}
        nodes = []

        for visited_id in visited_entities:
            if visited_id in entity_map:
                entity = entity_map[visited_id]
                entity_type = entity.get("entity_type", "CONCEPT")
                entity_text = entity.get("entity_text", "Unknown")

                # Highlight the main entity
                is_main = visited_id == entity_id
                nodes.append({
                    "id": visited_id,
                    "label": entity_text,
                    "title": f"{entity_text} ({entity_type})",
                    "type": entity_type,
                    "color": "#FF0000" if is_main else get_color_for_entity_type(entity_type),
                    "font": {"size": 14 if is_main else 12},
                    "size": 35 if is_main else 25,
                    "borderWidth": 3 if is_main else 1,
                })

        # Build edges
        edges = []
        edges_seen = set()

        for rel in all_relationships:
            source_id = str(rel.get("source_entity_id", ""))
            target_id = str(rel.get("target_entity_id", ""))
            rel_type = rel.get("relationship_type", "UNKNOWN")
            confidence = rel.get("confidence", 0.5)
            evidence = rel.get("evidence", "")

            if source_id in visited_entities and target_id in visited_entities:
                edge_key = tuple(sorted([source_id, target_id])) + (rel_type,)
                if edge_key not in edges_seen:
                    edges_seen.add(edge_key)
                    edges.append({
                        "from": source_id,
                        "to": target_id,
                        "label": rel_type,
                        "title": f"{rel_type} (Confidence: {confidence:.2f})\n{evidence}",
                        "value": confidence,
                        "width": min(confidence * 5, 4),
                        "color": {"color": f"rgba(100, 150, 200, {confidence})"},
                        "font": {"size": 10},
                    })

        return {
            "document_id": document_id,
            "center_entity": entity_id,
            "depth": depth,
            "nodes": nodes,
            "edges": edges,
            "stats": {
                "total_entities": len(nodes),
                "total_relationships": len(edges),
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting entity neighborhood for {entity_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/statistics")
async def get_global_graph_statistics(
    db: Session = Depends(get_db)
):
    """Get global statistics about all entities and relationships across all documents."""
    try:
        if not settings.enable_graph_rag:
            raise HTTPException(
                status_code=501,
                detail="Graph RAG features are not enabled"
            )

        entity_service = EntityExtractionService(db)
        stats = entity_service.get_entity_statistics()

        return {
            "timestamp": "now",
            "statistics": stats
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting global graph statistics: {e}")
        raise HTTPException(status_code=500, detail=str(e))
