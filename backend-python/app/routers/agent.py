from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import logging

from app.database import get_db
from app.services.agent_service import AgentService
from app.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


class AgentChatRequest(BaseModel):
    message: str
    conversation_history: Optional[List[Dict[str, str]]] = None
    provider: Optional[str] = None


class AgentChatResponse(BaseModel):
    answer: str
    steps: List[Dict[str, Any]]
    tools_used: List[str]
    limit_warning: Optional[str] = None
    has_citations: bool = True
    citation_warning: Optional[str] = None


@router.post("/agent/chat", response_model=AgentChatResponse)
async def agent_chat(
    request: AgentChatRequest,
    db: Session = Depends(get_db)
):
    """
    Chat with the LangChain agent.

    The agent can:
    - Search documents using semantic search
    - List available documents
    - Get document statistics
    - Answer questions based on document content
    """
    try:
        # Use Ollama if configured
        provider = request.provider if request.provider else ("ollama" if settings.use_ollama else "openai")

        # Create agent service
        agent_service = AgentService(db=db, provider=provider)

        # Process message
        result = agent_service.chat(
            message=request.message,
            conversation_history=request.conversation_history
        )

        return AgentChatResponse(
            answer=result["answer"],
            steps=result["steps"],
            tools_used=result["tools_used"],
            limit_warning=result.get("limit_warning"),
            has_citations=result.get("has_citations", True),
            citation_warning=result.get("citation_warning")
        )

    except Exception as e:
        logger.error(f"Error in agent chat: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/agent/info")
async def agent_info():
    """Get information about the agent and its capabilities."""
    return {
        "name": "InsightAI Document Agent",
        "description": "LangChain-powered agent for document analysis and question answering",
        "capabilities": [
            "Semantic search across uploaded documents",
            "List and browse available documents",
            "Get statistics about document collection",
            "Answer questions based on document content",
            "Multi-step reasoning with tool usage"
        ],
        "tools": [
            {
                "name": "search_documents",
                "description": "Search for information in uploaded PDF documents"
            },
            {
                "name": "list_documents",
                "description": "List all uploaded documents with metadata"
            },
            {
                "name": "get_document_stats",
                "description": "Get statistics about the document collection"
            },
            {
                "name": "get_current_time",
                "description": "Get the current date and time"
            }
        ],
        "framework": "LangChain",
        "agent_type": "ReAct (Reasoning + Acting)",
        "llm_model": settings.ollama_model,
        "embedding_model": settings.ollama_embedding_model
    }
