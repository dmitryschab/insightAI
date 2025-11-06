from typing import List, Dict, Any, Optional
import logging
from datetime import datetime
import json
import time

from langchain.agents import AgentExecutor, initialize_agent, AgentType
from langchain.tools import Tool
from langchain.prompts import PromptTemplate
from langchain_community.chat_models import ChatOllama
from langchain.memory import ConversationBufferMemory
from langchain.schema import SystemMessage, HumanMessage, AIMessage
from langsmith import traceable
from sqlalchemy.orm import Session

from app.database import DocumentEmbedding, Document as DBDocument
from app.services.embedding_service import EmbeddingService
from app.services.observability_service import observability
from app.config import settings

logger = logging.getLogger(__name__)


class AgentService:
    """LangChain agent with tools for document operations."""

    def __init__(self, db: Session, provider: str = "ollama"):
        self.db = db
        self.provider = provider
        self.embedding_service = EmbeddingService(provider=provider)

        # Initialize LLM
        self.llm = ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=0.7,
        )

        # Create tools
        self.tools = self._create_tools()

        # Create agent
        self.agent = self._create_agent()

        logger.info(f"Agent initialized with {len(self.tools)} tools")

    def _create_tools(self) -> List[Tool]:
        """Create tools that the agent can use."""

        def search_documents(query: str) -> str:
            """Search for information in uploaded documents using semantic search.

            IMPORTANT: Returns results with citation information. You MUST cite these sources
            in your response using the format [Source: filename, Chunk X].
            """
            try:
                # Heuristic: If the user didn't explicitly ask for "all documents",
                # scope search to the most recently processed document to reduce stale/noisy matches.
                scope_to_latest = True
                q_lower = (query or "").lower()
                if "all documents" in q_lower or "all files" in q_lower or "across all" in q_lower:
                    scope_to_latest = False

                # Find latest processed document if scoping is enabled
                latest_doc_id = None
                latest_doc_name = None
                if scope_to_latest:
                    latest = (
                        self.db.query(DBDocument)
                        .filter(DBDocument.Status.in_(['processed', 'completed']))
                        .order_by(DBDocument.UploadedAt.desc())
                        .first()
                    )
                    if latest is not None:
                        latest_doc_id = latest.Id
                        latest_doc_name = latest.FileName

                # Generate query embedding
                query_embedding = self.embedding_service.embed_text(query)

                # Search vector database
                base_query = self.db.query(
                    DocumentEmbedding,
                    DocumentEmbedding.embedding.cosine_distance(query_embedding).label("distance")
                )
                if latest_doc_id is not None:
                    base_query = base_query.filter(DocumentEmbedding.document_id == latest_doc_id)
                results = base_query.order_by("distance").limit(5).all()

                if not results:
                    return "No relevant information found in documents."

                # Format results with explicit citation markers including page numbers
                header = "SEARCH RESULTS WITH CITATIONS:\n"
                if latest_doc_name:
                    header += f"(Scoped to latest document: {latest_doc_name})\n"
                output = [header]
                for idx, (embedding, distance) in enumerate(results, 1):
                    doc = self.db.query(DBDocument).filter(DBDocument.Id == embedding.document_id).first()
                    similarity = (1 - distance) * 100
                    filename = doc.FileName if doc else 'Unknown'
                    chunk_num = embedding.chunk_index
                    doc_id = str(doc.Id) if doc else ''

                    # Extract page number from metadata if available
                    import json
                    try:
                        metadata = json.loads(embedding.chunk_metadata) if embedding.chunk_metadata else {}
                    except Exception:
                        # Fallback for legacy records stored as Python dict string
                        try:
                            import ast
                            metadata = ast.literal_eval(embedding.chunk_metadata) if embedding.chunk_metadata else {}
                        except Exception:
                            metadata = {}
                    page_num = metadata.get('page')
                    page_info = f", Page {page_num + 1}" if isinstance(page_num, int) else ""

                    output.append(
                        f"[CITATION {idx}] Source: {filename}, Chunk {chunk_num}{page_info}\n"
                        f"Document ID: {doc_id}\n"
                        f"Relevance: {similarity:.1f}%\n"
                        f"Content: {embedding.content}\n"
                        f"[USE THIS CITATION: [Source: {filename}, Chunk {chunk_num}{page_info}, DocID: {doc_id}]]\n"
                    )

                output.append("\nREMINDER: You MUST include citations in your answer using the format shown above.")
                return "\n---\n".join(output)
            except Exception as e:
                logger.error(f"Error in search_documents tool: {e}")
                return f"Error searching documents: {str(e)}"

        def list_documents(query: str = "") -> str:
            """List all uploaded documents and their status."""
            try:
                docs = self.db.query(DBDocument).order_by(DBDocument.UploadedAt.desc()).all()

                if not docs:
                    return "No documents have been uploaded yet."

                output = ["Available documents:"]
                for doc in docs:
                    status_emoji = {
                        'completed': '✅',
                        'processing': '⏳',
                        'failed': '❌',
                        'pending': '⏸️'
                    }.get(doc.Status, '❓')

                    size_mb = doc.FileSize / (1024 * 1024)
                    output.append(
                        f"- {status_emoji} {doc.FileName} "
                        f"({size_mb:.2f} MB, {doc.ChunkCount} chunks, "
                        f"uploaded {doc.UploadedAt.strftime('%Y-%m-%d %H:%M')})"
                    )

                return "\n".join(output)
            except Exception as e:
                logger.error(f"Error in list_documents tool: {e}")
                return f"Error listing documents: {str(e)}"

        def get_document_stats(query: str = "") -> str:
            """Get statistics about the document collection."""
            try:
                total_docs = self.db.query(DBDocument).count()
                completed_docs = self.db.query(DBDocument).filter(DBDocument.Status == 'completed').count()
                total_chunks = self.db.query(DocumentEmbedding).count()

                # Calculate total size
                total_size = self.db.query(DBDocument).with_entities(
                    self.db.query(DBDocument).session.query(
                        self.db.query(DBDocument).session.query(
                            DBDocument
                        ).statement.columns.fileSize
                    ).label('total')
                ).scalar() or 0

                # Simpler approach
                docs = self.db.query(DBDocument).all()
                total_size = sum(doc.FileSize for doc in docs)
                total_size_mb = total_size / (1024 * 1024)

                return (
                    f"Document Collection Statistics:\n"
                    f"- Total documents: {total_docs}\n"
                    f"- Processed documents: {completed_docs}\n"
                    f"- Total chunks: {total_chunks}\n"
                    f"- Total size: {total_size_mb:.2f} MB\n"
                    f"- Average chunks per document: {total_chunks / total_docs if total_docs > 0 else 0:.1f}"
                )
            except Exception as e:
                logger.error(f"Error in get_document_stats tool: {e}")
                return f"Error getting statistics: {str(e)}"

        def get_current_time(query: str = "") -> str:
            """Get the current date and time."""
            return f"Current date and time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

        # Define tools
        tools = [
            Tool(
                name="search_documents",
                func=search_documents,
                description=(
                    "Search for information in uploaded PDF documents using semantic search. "
                    "Use this when the user asks questions about document content. "
                    "Input should be a search query or question. "
                    "CRITICAL: This tool returns results with citation information. "
                    "You MUST include citations in your answer using format [Source: filename, Chunk X]."
                )
            ),
            Tool(
                name="list_documents",
                func=list_documents,
                description=(
                    "List all uploaded documents with their status and metadata. "
                    "Use this when the user wants to know what documents are available."
                )
            ),
            Tool(
                name="get_document_stats",
                func=get_document_stats,
                description=(
                    "Get statistics about the document collection (total count, size, chunks, etc.). "
                    "Use this when the user asks about overall statistics or collection info."
                )
            ),
            Tool(
                name="get_current_time",
                func=get_current_time,
                description="Get the current date and time. Use this when the user asks about the current time or date."
            ),
        ]

        return tools

    def _create_agent(self) -> AgentExecutor:
        """Create ReAct agent with tools."""

        # Use initialize_agent for simpler setup
        agent_executor = initialize_agent(
            tools=self.tools,
            llm=self.llm,
            agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION,
            verbose=True,
            max_iterations=12,
            max_execution_time=45,
            early_stopping_method="generate",
            handle_parsing_errors=True,
            return_intermediate_steps=True,
            agent_kwargs={
                "prefix": """You are a helpful AI assistant for document analysis with STRICT CITATION REQUIREMENTS.

CRITICAL RULES:
1. When answering questions about document content, you MUST use the search_documents tool
2. You MUST cite your sources using this exact format: [Source: filename, Chunk X]
3. NEVER make up information or use general knowledge when asked about document content
4. If the search returns no results, say "I could not find information about this in the documents"
5. ALWAYS include citations immediately after each claim from documents

Example response format:
"The document states that sorting algorithms take a sequence of numbers as input [Source: Sorting.pdf, Chunk 5].
The worst-case time complexity is O(n²) [Source: Sorting.pdf, Chunk 12]."

Available tools:"""
            }
        )

        return agent_executor

    @traceable(name="agent_chat", run_type="chain")
    def chat(self, message: str, conversation_history: Optional[List[Dict[str, str]]] = None) -> Dict[str, Any]:
        """
        Process a user message with the agent.

        Args:
            message: User's message/question
            conversation_history: Optional conversation history

        Returns:
            Dict with answer, intermediate steps, and metadata
        """
        start_time = time.time()

        try:
            logger.info(f"Processing agent query: {message[:100]}...")

            # Execute agent (automatically traced by LangSmith)
            result = self.agent.invoke({
                "input": message
            })

            # Extract information
            answer = result.get("output", "I couldn't generate an answer.")
            intermediate_steps = result.get("intermediate_steps", [])

            # Format intermediate steps for logging
            steps = []
            used_search = False
            for action, observation in intermediate_steps:
                if action.tool == "search_documents":
                    used_search = True
                steps.append({
                    "tool": action.tool,
                    "tool_input": action.tool_input,
                    "observation": observation[:200] + "..." if len(observation) > 200 else observation
                })

            # Detect iteration/time limits
            limit_warning = ""
            if isinstance(answer, str) and "Agent stopped due to iteration limit or time limit" in answer:
                limit_warning = "\n\nNote: The agent hit its safety limits (steps/time). I stopped early; try asking a narrower question or allow more steps."

            # Citation validation
            has_citations = "[Source:" in answer
            citation_warning = ""

            if used_search and not has_citations:
                citation_warning = "\n\n⚠️ WARNING: This response may lack proper citations. Please verify the information."
                logger.warning("Agent used search but did not include citations in response")

            # Calculate latency
            latency_ms = (time.time() - start_time) * 1000

            # Log metrics to observability
            observability.log_metric("agent_chat_latency_ms", latency_ms, {
                "provider": self.provider,
                "model": settings.ollama_model,
                "tools_used": len(steps),
                "has_citations": str(has_citations)
            })

            logger.info(f"Agent completed with {len(steps)} steps in {latency_ms:.2f}ms. Citations: {has_citations}")

            return {
                "answer": answer + citation_warning + limit_warning,
                "steps": steps,
                "tools_used": [step["tool"] for step in steps],
                "has_citations": has_citations,
                "citation_warning": citation_warning if citation_warning else None,
                "limit_warning": limit_warning if limit_warning else None,
                "latency_ms": round(latency_ms, 2)
            }

        except Exception as e:
            logger.error(f"Error in agent chat: {e}", exc_info=True)
            latency_ms = (time.time() - start_time) * 1000

            # Log error metric
            observability.log_metric("agent_chat_error", 1, {
                "provider": self.provider,
                "error": str(e)[:100]
            })

            return {
                "answer": f"I encountered an error: {str(e)}",
                "steps": [],
                "tools_used": [],
                "latency_ms": round(latency_ms, 2)
            }
