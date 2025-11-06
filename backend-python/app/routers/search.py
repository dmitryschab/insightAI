from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
import logging
import time

from langsmith import traceable
from app.database import get_db, DocumentEmbedding
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import LLMService
from app.services.observability_service import observability
from app.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5
    document_id: Optional[str] = None
    provider: Optional[str] = None  # Will use config default


class SearchResult(BaseModel):
    chunk_id: str
    document_id: str
    content: str
    chunk_index: int
    similarity: float
    metadata: Optional[str] = None


@router.post("/search", response_model=List[SearchResult])
@traceable(name="semantic_search", run_type="retriever")
async def semantic_search(
    request: SearchRequest,
    db: Session = Depends(get_db)
):
    """Perform semantic search using vector similarity."""
    start_time = time.time()

    try:
        # Use Ollama if configured, otherwise use provided or default to OpenAI
        provider = request.provider if request.provider else ("ollama" if settings.use_ollama else "openai")

        # Generate query embedding
        embedding_service = EmbeddingService(provider=provider)
        query_embedding = embedding_service.embed_text(request.query)

        # Perform vector similarity search
        # Using cosine distance with pgvector
        query = db.query(
            DocumentEmbedding,
            DocumentEmbedding.embedding.cosine_distance(query_embedding).label("distance")
        )

        # Filter by document if specified
        if request.document_id:
            import uuid
            query = query.filter(DocumentEmbedding.document_id == uuid.UUID(request.document_id))

        # Order by similarity and limit
        results = query.order_by("distance").limit(request.top_k).all()

        # Convert to response format
        search_results = []
        for embedding, distance in results:
            similarity = 1 - distance  # Convert distance to similarity
            search_results.append(SearchResult(
                chunk_id=str(embedding.id),
                document_id=str(embedding.document_id),
                content=embedding.content,
                chunk_index=embedding.chunk_index,
                similarity=similarity,
                metadata=embedding.chunk_metadata
            ))

        # Calculate latency and log metrics
        latency_ms = (time.time() - start_time) * 1000

        observability.log_metric("search_latency_ms", latency_ms, {
            "provider": provider,
            "top_k": request.top_k,
            "results_count": len(search_results),
            "query_length": len(request.query)
        })

        logger.info(f"Found {len(search_results)} results for query: {request.query[:50]}... in {latency_ms:.2f}ms")
        return search_results

    except Exception as e:
        latency_ms = (time.time() - start_time) * 1000
        logger.error(f"Error performing search: {e}")

        observability.log_metric("search_error", 1, {
            "error": str(e)[:100]
        })

        raise HTTPException(status_code=500, detail=str(e))


class AnswerRequest(BaseModel):
    query: str
    top_k: int = 5
    document_id: Optional[str] = None
    provider: Optional[str] = None  # Will use config default


class AnswerResponse(BaseModel):
    answer: str
    sources: List[SearchResult]


@router.post("/answer", response_model=AnswerResponse)
@traceable(name="answer_question_rag", run_type="chain")
async def answer_question(
    request: AnswerRequest,
    db: Session = Depends(get_db)
):
    """Answer question using RAG (Retrieval Augmented Generation)."""
    start_time = time.time()

    try:
        # Use Ollama if configured, otherwise use provided or default to OpenAI
        provider = request.provider if request.provider else ("ollama" if settings.use_ollama else "openai")

        # Step 1: Search for relevant chunks
        embedding_service = EmbeddingService(provider=provider)
        query_embedding = embedding_service.embed_text(request.query)

        # Perform vector similarity search
        query = db.query(
            DocumentEmbedding,
            DocumentEmbedding.embedding.cosine_distance(query_embedding).label("distance")
        )

        # Filter by document if specified
        if request.document_id:
            import uuid
            query = query.filter(DocumentEmbedding.document_id == uuid.UUID(request.document_id))

        # Order by similarity and limit
        results = query.order_by("distance").limit(request.top_k).all()

        # Convert to response format and collect context
        search_results = []
        context_chunks = []
        for embedding, distance in results:
            similarity = 1 - distance
            search_results.append(SearchResult(
                chunk_id=str(embedding.id),
                document_id=str(embedding.document_id),
                content=embedding.content,
                chunk_index=embedding.chunk_index,
                similarity=similarity,
                metadata=embedding.chunk_metadata
            ))
            context_chunks.append(embedding.content)

        if not context_chunks:
            raise HTTPException(
                status_code=404,
                detail="No relevant context found. Make sure documents are processed."
            )

        logger.info(f"Found {len(context_chunks)} chunks for RAG")

        # Step 2: Generate answer using LLM
        llm_service = LLMService(provider=provider)
        answer = llm_service.generate_answer(request.query, context_chunks)

        # Calculate latency and log metrics
        latency_ms = (time.time() - start_time) * 1000

        observability.log_metric("rag_answer_latency_ms", latency_ms, {
            "provider": provider,
            "chunks_retrieved": len(context_chunks),
            "query_length": len(request.query),
            "answer_length": len(answer)
        })

        logger.info(f"Generated RAG answer in {latency_ms:.2f}ms")

        return AnswerResponse(
            answer=answer,
            sources=search_results
        )

    except HTTPException:
        raise
    except Exception as e:
        latency_ms = (time.time() - start_time) * 1000
        logger.error(f"Error generating answer: {e}")

        observability.log_metric("rag_answer_error", 1, {
            "error": str(e)[:100]
        })

        raise HTTPException(status_code=500, detail=str(e))
