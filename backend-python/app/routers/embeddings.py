from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List
import logging

from app.services.embedding_service import EmbeddingService

router = APIRouter()
logger = logging.getLogger(__name__)


class EmbedRequest(BaseModel):
    text: str
    provider: str = "openai"


class EmbedBatchRequest(BaseModel):
    texts: List[str]
    provider: str = "openai"


@router.post("/embed")
async def embed_text(request: EmbedRequest):
    """Generate embedding for a single text."""
    try:
        embedding_service = EmbeddingService(provider=request.provider)
        embedding = embedding_service.embed_text(request.text)

        return {
            "embedding": embedding,
            "dimension": len(embedding),
            "provider": request.provider
        }

    except Exception as e:
        logger.error(f"Error generating embedding: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/embed-batch")
async def embed_batch(request: EmbedBatchRequest):
    """Generate embeddings for multiple texts."""
    try:
        embedding_service = EmbeddingService(provider=request.provider)
        embeddings = embedding_service.embed_documents(request.texts)

        return {
            "embeddings": embeddings,
            "count": len(embeddings),
            "dimension": len(embeddings[0]) if embeddings else 0,
            "provider": request.provider
        }

    except Exception as e:
        logger.error(f"Error generating embeddings: {e}")
        raise HTTPException(status_code=500, detail=str(e))
