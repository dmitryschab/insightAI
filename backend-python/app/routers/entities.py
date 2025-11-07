"""
Entity and Graph API Endpoints

Provides REST API for entity extraction, relationships, and knowledge graph operations.
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from typing import List, Optional
import logging

from app.database import get_db
from app.services.entity_extraction_service import EntityExtractionService
from app.services.relationship_extraction_service import RelationshipExtractionService
from app.services.graph_builder_service import GraphBuilderService
from app.services.hybrid_retrieval_service import HybridRetrievalService
from app.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/entities/document/{document_id}")
async def get_document_entities(
    document_id: str,
    entity_types: Optional[List[str]] = Query(None),
    db: Session = Depends(get_db)
):
    """Get all entities for a specific document."""
    try:
        if not settings.enable_graph_rag:
            raise HTTPException(
                status_code=501,
                detail="Graph RAG features are not enabled"
            )

        service = EntityExtractionService(db)
        entities = service.get_entities_by_document(
            document_id=document_id,
            entity_types=entity_types
        )

        return {
            "document_id": document_id,
            "entity_count": len(entities),
            "entities": entities
        }

    except Exception as e:
        logger.error(f"Error getting entities for document {document_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/entities/statistics")
async def get_entity_statistics(
    document_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get entity extraction statistics."""
    try:
        if not settings.enable_graph_rag:
            raise HTTPException(
                status_code=501,
                detail="Graph RAG features are not enabled"
            )

        service = EntityExtractionService(db)
        stats = service.get_entity_statistics(document_id=document_id)

        return stats

    except Exception as e:
        logger.error(f"Error getting entity statistics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/relationships/entity/{entity_id}")
async def get_entity_relationships(
    entity_id: str,
    relationship_types: Optional[List[str]] = Query(None),
    min_confidence: Optional[float] = None,
    db: Session = Depends(get_db)
):
    """Get all relationships for a specific entity."""
    try:
        if not settings.enable_graph_rag:
            raise HTTPException(
                status_code=501,
                detail="Graph RAG features are not enabled"
            )

        service = RelationshipExtractionService(db)
        relationships = service.get_entity_relationships(
            entity_id=entity_id,
            relationship_types=relationship_types,
            min_confidence=min_confidence
        )

        return {
            "entity_id": entity_id,
            "relationship_count": len(relationships),
            "relationships": relationships
        }

    except Exception as e:
        logger.error(f"Error getting relationships for entity {entity_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/graph/statistics")
async def get_graph_statistics(
    document_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get knowledge graph statistics."""
    try:
        if not settings.enable_graph_rag:
            raise HTTPException(
                status_code=501,
                detail="Graph RAG features are not enabled"
            )

        service = GraphBuilderService(db)
        stats = service.get_graph_statistics(document_id=document_id)

        return stats

    except Exception as e:
        logger.error(f"Error getting graph statistics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/graph/neighbors/{entity_id}")
async def get_entity_neighbors(
    entity_id: str,
    max_hops: int = Query(1, ge=1, le=3),
    db: Session = Depends(get_db)
):
    """Find neighboring entities in the knowledge graph."""
    try:
        if not settings.enable_graph_rag:
            raise HTTPException(
                status_code=501,
                detail="Graph RAG features are not enabled"
            )

        service = GraphBuilderService(db)
        service.build_graph()
        neighbors = service.find_neighbors(
            entity_id=entity_id,
            max_hops=max_hops
        )

        return {
            "entity_id": entity_id,
            "max_hops": max_hops,
            "neighbor_count": len(neighbors),
            "neighbors": neighbors
        }

    except Exception as e:
        logger.error(f"Error finding neighbors for entity {entity_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/graph/path/{source_id}/{target_id}")
async def find_entity_path(
    source_id: str,
    target_id: str,
    db: Session = Depends(get_db)
):
    """Find shortest path between two entities in the knowledge graph."""
    try:
        if not settings.enable_graph_rag:
            raise HTTPException(
                status_code=501,
                detail="Graph RAG features are not enabled"
            )

        service = GraphBuilderService(db)
        service.build_graph()
        path = service.find_shortest_path(
            source_entity_id=source_id,
            target_entity_id=target_id
        )

        if path is None:
            return {
                "source_id": source_id,
                "target_id": target_id,
                "path_found": False,
                "message": "No path exists between these entities"
            }

        return {
            "source_id": source_id,
            "target_id": target_id,
            "path_found": True,
            "path_length": len(path),
            "path": path
        }

    except Exception as e:
        logger.error(f"Error finding path between {source_id} and {target_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/graph/communities")
async def detect_communities(
    algorithm: Optional[str] = "louvain",
    db: Session = Depends(get_db)
):
    """Detect communities in the knowledge graph."""
    try:
        if not settings.enable_graph_rag:
            raise HTTPException(
                status_code=501,
                detail="Graph RAG features are not enabled"
            )

        service = GraphBuilderService(db)
        service.build_graph()

        # Detect communities
        communities = service.detect_communities(algorithm=algorithm)

        # Store results
        stored = service.store_communities(communities, algorithm=algorithm)

        # Get community distribution
        community_counts = {}
        for entity_id, community_id in communities.items():
            community_counts[community_id] = community_counts.get(community_id, 0) + 1

        return {
            "algorithm": algorithm,
            "total_entities": len(communities),
            "total_communities": len(community_counts),
            "stored": stored,
            "community_distribution": community_counts
        }

    except Exception as e:
        logger.error(f"Error detecting communities: {e}")
        raise HTTPException(status_code=500, detail=str(e))
