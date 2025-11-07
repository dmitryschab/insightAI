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
from sqlalchemy import text

from app.database import DocumentEmbedding, Document as DBDocument
from app.services.embedding_service import EmbeddingService
from app.services.hybrid_retrieval_service import HybridRetrievalService
from app.services.graph_builder_service import GraphBuilderService
from app.services.entity_extraction_service import EntityExtractionService
from app.services.observability_service import observability
from app.config import settings

logger = logging.getLogger(__name__)


class AgentService:
    """LangChain agent with tools for document operations."""

    def __init__(self, db: Session, provider: str = "ollama"):
        self.db = db
        self.provider = provider
        self.embedding_service = EmbeddingService(provider=provider)

        # Initialize Graph RAG services if enabled
        if settings.enable_graph_rag:
            self.hybrid_retrieval = HybridRetrievalService(db, self.embedding_service)
            self.graph_builder = GraphBuilderService(db)
            self.entity_service = EntityExtractionService(db)
            logger.info("Graph RAG services initialized")
        else:
            self.hybrid_retrieval = None
            self.graph_builder = None
            self.entity_service = None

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

        def hybrid_search(query: str) -> str:
            """
            Advanced search using hybrid retrieval (vector + graph + keyword).
            More powerful than regular search for complex queries.
            """
            if not settings.enable_graph_rag or self.hybrid_retrieval is None:
                return "Hybrid search is not enabled. Using regular search instead."

            try:
                results = self.hybrid_retrieval.hybrid_search(
                    query=query,
                    top_k=5,
                    use_vector=True,
                    use_graph=True,
                    use_keyword=True
                )

                if not results:
                    return "No relevant information found using hybrid search."

                output = ["HYBRID SEARCH RESULTS (Vector + Graph + Keyword):\n"]
                for idx, result in enumerate(results, 1):
                    doc = self.db.query(DBDocument).filter(
                        DBDocument.Id == result['document_id']
                    ).first()
                    filename = doc.FileName if doc else 'Unknown'

                    output.append(
                        f"[RESULT {idx}] Source: {filename}\n"
                        f"Combined Score: {result['scores']['combined']:.2f} "
                        f"(Vector: {result['scores']['vector']:.2f}, "
                        f"Graph: {result['scores']['graph']:.2f}, "
                        f"Keyword: {result['scores']['keyword']:.2f})\n"
                        f"Content: {result['content']}\n"
                        f"[CITE AS: [Source: {filename}]]\n"
                    )

                return "\n---\n".join(output)
            except Exception as e:
                logger.error(f"Error in hybrid_search tool: {e}")
                return f"Error performing hybrid search: {str(e)}"

        def find_related_entities(entity_name: str) -> str:
            """Find entities related to a given entity through the knowledge graph."""
            if not settings.enable_graph_rag or self.graph_builder is None:
                return "Graph features are not enabled."

            try:
                # Find entity by name
                query = """
                    SELECT id, entity_text, entity_type
                    FROM document_entities
                    WHERE LOWER(entity_text) LIKE LOWER(:entity_name)
                    LIMIT 1
                """
                result = self.db.execute(
                    text(query),
                    {"entity_name": f"%{entity_name}%"}
                )
                entity = result.fetchone()

                if not entity:
                    return f"Entity '{entity_name}' not found in knowledge graph."

                entity_id = str(entity[0])

                # Find neighbors in graph
                self.graph_builder.build_graph()
                neighbors = self.graph_builder.find_neighbors(
                    entity_id=entity_id,
                    max_hops=2
                )

                if not neighbors:
                    return f"No related entities found for '{entity_name}'."

                output = [f"Related entities for '{entity_name}' ({entity[2]}):\n"]
                for neighbor in neighbors[:10]:  # Limit to top 10
                    output.append(
                        f"- {neighbor['entity_text']} ({neighbor['entity_type']})\n"
                        f"  Relationship: {neighbor['relationship_type']}\n"
                        f"  Confidence: {neighbor['confidence']:.2f}\n"
                        f"  Hops: {neighbor['hops']}"
                    )

                return "\n".join(output)
            except Exception as e:
                logger.error(f"Error in find_related_entities tool: {e}")
                return f"Error finding related entities: {str(e)}"

        def find_entity_mentions(entity_name: str) -> str:
            """Find all mentions of an entity across documents."""
            if not settings.enable_graph_rag:
                return "Entity features are not enabled."

            try:
                query = """
                    SELECT
                        de.entity_text,
                        de.entity_type,
                        de.confidence,
                        d."FileName",
                        e.content,
                        de.chunk_id
                    FROM document_entities de
                    JOIN document_embeddings e ON de.chunk_id = e.id::text
                    JOIN "Documents" d ON de.document_id = d."Id"
                    WHERE LOWER(de.entity_text) LIKE LOWER(:entity_name)
                    ORDER BY de.confidence DESC
                    LIMIT 10
                """

                result = self.db.execute(
                    text(query),
                    {"entity_name": f"%{entity_name}%"}
                )
                mentions = result.fetchall()

                if not mentions:
                    return f"No mentions of '{entity_name}' found in documents."

                output = [f"Mentions of '{entity_name}' across documents:\n"]
                for idx, mention in enumerate(mentions, 1):
                    output.append(
                        f"{idx}. {mention[0]} ({mention[1]}) in {mention[3]}\n"
                        f"   Confidence: {mention[2]:.2f}\n"
                        f"   Context: {mention[4][:150]}...\n"
                    )

                return "\n".join(output)
            except Exception as e:
                logger.error(f"Error in find_entity_mentions tool: {e}")
                return f"Error finding entity mentions: {str(e)}"

        def get_graph_statistics(query: str = "") -> str:
            """Get statistics about the knowledge graph."""
            if not settings.enable_graph_rag or self.graph_builder is None:
                return "Graph features are not enabled."

            try:
                stats = self.graph_builder.get_graph_statistics()

                if not stats:
                    return "Knowledge graph has not been built yet."

                output = [
                    "Knowledge Graph Statistics:",
                    f"- Nodes (entities): {stats.get('node_count', 0)}",
                    f"- Edges (relationships): {stats.get('edge_count', 0)}",
                    f"- Graph density: {stats.get('density', 0):.4f}",
                    f"- Connected: {stats.get('is_connected', False)}",
                    f"- Connected components: {stats.get('connected_components', 0)}",
                    f"- Average clustering: {stats.get('avg_clustering', 0):.4f}",
                ]

                if 'top_central_nodes' in stats:
                    output.append("\nMost central entities:")
                    for node in stats['top_central_nodes'][:5]:
                        output.append(
                            f"  - {node['entity_text']} "
                            f"(centrality: {node['centrality']:.3f})"
                        )

                return "\n".join(output)
            except Exception as e:
                logger.error(f"Error in get_graph_statistics tool: {e}")
                return f"Error getting graph statistics: {str(e)}"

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

        # Add Graph RAG tools if enabled
        if settings.enable_graph_rag:
            tools.extend([
                Tool(
                    name="hybrid_search",
                    func=hybrid_search,
                    description=(
                        "Advanced hybrid search combining vector similarity, knowledge graph, and keyword search. "
                        "Use this for complex queries or when you need more comprehensive results. "
                        "More powerful than regular search_documents."
                    )
                ),
                Tool(
                    name="find_related_entities",
                    func=find_related_entities,
                    description=(
                        "Find entities related to a specific entity through the knowledge graph. "
                        "Use this to explore relationships between concepts, people, organizations, etc. "
                        "Input should be an entity name."
                    )
                ),
                Tool(
                    name="find_entity_mentions",
                    func=find_entity_mentions,
                    description=(
                        "Find all mentions of a specific entity across all documents. "
                        "Use this to track where and how an entity is discussed. "
                        "Input should be an entity name."
                    )
                ),
                Tool(
                    name="get_graph_statistics",
                    func=get_graph_statistics,
                    description=(
                        "Get statistics about the knowledge graph (entities, relationships, structure). "
                        "Use this when the user asks about graph/entity statistics or wants to understand the knowledge base structure."
                    )
                ),
            ])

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
