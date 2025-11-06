"""Unit tests for AgentService"""
import pytest
from unittest.mock import MagicMock, patch, call
from datetime import datetime
from app.services.agent_service import AgentService


@pytest.fixture
def mock_db():
    """Mock database session"""
    return MagicMock()


@pytest.fixture
def mock_settings():
    """Mock settings"""
    with patch('app.services.agent_service.settings') as mock:
        mock.ollama_model = "qwen2.5:7b"
        mock.ollama_base_url = "http://localhost:11434"
        yield mock


@pytest.fixture
def mock_observability():
    """Mock observability service"""
    with patch('app.services.agent_service.observability') as mock:
        yield mock


@pytest.fixture
def mock_embedding_service():
    """Mock embedding service"""
    with patch('app.services.agent_service.EmbeddingService') as mock_class:
        mock_service = MagicMock()
        mock_class.return_value = mock_service
        mock_service.embed_text.return_value = [0.1] * 768
        yield mock_service


@pytest.fixture
def mock_llm():
    """Mock ChatOllama LLM"""
    with patch('app.services.agent_service.ChatOllama') as mock_class:
        mock_llm = MagicMock()
        mock_class.return_value = mock_llm
        yield mock_llm


class TestAgentServiceInitialization:
    """Test AgentService initialization"""

    @pytest.mark.unit
    def test_initialization(self, mock_db, mock_settings, mock_embedding_service, mock_llm):
        """Test agent service initialization"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_init_agent.return_value = MagicMock()

            service = AgentService(mock_db, provider="ollama")

            assert service.db == mock_db
            assert service.provider == "ollama"
            assert len(service.tools) == 4  # search, list, stats, time
            assert service.agent is not None

    @pytest.mark.unit
    def test_creates_four_tools(self, mock_db, mock_settings, mock_embedding_service, mock_llm):
        """Test that agent creates exactly 4 tools"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_init_agent.return_value = MagicMock()

            service = AgentService(mock_db)

            assert len(service.tools) == 4
            tool_names = [tool.name for tool in service.tools]
            assert "search_documents" in tool_names
            assert "list_documents" in tool_names
            assert "get_document_stats" in tool_names
            assert "get_current_time" in tool_names


class TestSearchDocumentsTool:
    """Test search_documents tool functionality"""

    @pytest.mark.unit
    def test_search_documents_returns_results(self, mock_db, mock_settings, mock_embedding_service, mock_llm):
        """Test search_documents tool with results"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_init_agent.return_value = MagicMock()

            # Create mock embedding and document
            mock_embedding = MagicMock()
            mock_embedding.document_id = "doc-123"
            mock_embedding.chunk_index = 5
            mock_embedding.content = "This is test content about machine learning."
            mock_embedding.chunk_metadata = '{"page": 10}'

            mock_document = MagicMock()
            mock_document.Id = "doc-123"
            mock_document.FileName = "ML_Guide.pdf"

            # Setup db query mock
            mock_query = MagicMock()
            mock_db.query.return_value = mock_query
            mock_query.filter.return_value = mock_query
            mock_query.order_by.return_value = mock_query
            mock_query.limit.return_value = mock_query
            mock_query.all.return_value = [(mock_embedding, 0.2)]  # distance 0.2
            mock_query.first.return_value = mock_document

            service = AgentService(mock_db)

            # Get the search_documents tool
            search_tool = next(tool for tool in service.tools if tool.name == "search_documents")

            # Execute search
            result = search_tool.func("machine learning")

            assert "ML_Guide.pdf" in result
            assert "Chunk 5" in result
            assert "Page 11" in result  # page 10 + 1
            assert "machine learning" in result
            assert "CITATION" in result
            mock_embedding_service.embed_text.assert_called_once_with("machine learning")

    @pytest.mark.unit
    def test_search_documents_no_results(self, mock_db, mock_settings, mock_embedding_service, mock_llm):
        """Test search_documents tool with no results"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_init_agent.return_value = MagicMock()

            # Setup db query to return no results
            mock_query = MagicMock()
            mock_db.query.return_value = mock_query
            mock_query.filter.return_value = mock_query
            mock_query.order_by.return_value = mock_query
            mock_query.limit.return_value = mock_query
            mock_query.all.return_value = []

            service = AgentService(mock_db)
            search_tool = next(tool for tool in service.tools if tool.name == "search_documents")

            result = search_tool.func("nonexistent query")

            assert "No relevant information found" in result

    @pytest.mark.unit
    def test_search_documents_error_handling(self, mock_db, mock_settings, mock_embedding_service, mock_llm):
        """Test search_documents tool error handling"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_init_agent.return_value = MagicMock()

            # Setup embedding service to raise error
            mock_embedding_service.embed_text.side_effect = Exception("Embedding failed")

            service = AgentService(mock_db)
            search_tool = next(tool for tool in service.tools if tool.name == "search_documents")

            result = search_tool.func("test query")

            assert "Error searching documents" in result


class TestListDocumentsTool:
    """Test list_documents tool functionality"""

    @pytest.mark.unit
    def test_list_documents_with_results(self, mock_db, mock_settings, mock_embedding_service, mock_llm):
        """Test list_documents tool with documents"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_init_agent.return_value = MagicMock()

            # Create mock documents
            mock_doc1 = MagicMock()
            mock_doc1.FileName = "Document1.pdf"
            mock_doc1.Status = "completed"
            mock_doc1.FileSize = 1024 * 1024 * 2.5  # 2.5 MB
            mock_doc1.ChunkCount = 50
            mock_doc1.UploadedAt = datetime(2024, 1, 15, 10, 30)

            mock_doc2 = MagicMock()
            mock_doc2.FileName = "Document2.pdf"
            mock_doc2.Status = "processing"
            mock_doc2.FileSize = 1024 * 1024 * 1.2  # 1.2 MB
            mock_doc2.ChunkCount = 20
            mock_doc2.UploadedAt = datetime(2024, 1, 16, 14, 45)

            # Setup db query
            mock_query = MagicMock()
            mock_db.query.return_value = mock_query
            mock_query.order_by.return_value = mock_query
            mock_query.all.return_value = [mock_doc2, mock_doc1]

            service = AgentService(mock_db)
            list_tool = next(tool for tool in service.tools if tool.name == "list_documents")

            result = list_tool.func()

            assert "Document1.pdf" in result
            assert "Document2.pdf" in result
            assert "2.50 MB" in result
            assert "1.20 MB" in result
            assert "50 chunks" in result
            assert "20 chunks" in result
            assert "✅" in result  # completed emoji
            assert "⏳" in result  # processing emoji

    @pytest.mark.unit
    def test_list_documents_empty(self, mock_db, mock_settings, mock_embedding_service, mock_llm):
        """Test list_documents tool with no documents"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_init_agent.return_value = MagicMock()

            mock_query = MagicMock()
            mock_db.query.return_value = mock_query
            mock_query.order_by.return_value = mock_query
            mock_query.all.return_value = []

            service = AgentService(mock_db)
            list_tool = next(tool for tool in service.tools if tool.name == "list_documents")

            result = list_tool.func()

            assert "No documents have been uploaded" in result


class TestGetDocumentStatsTool:
    """Test get_document_stats tool functionality"""

    @pytest.mark.unit
    def test_get_document_stats(self, mock_db, mock_settings, mock_embedding_service, mock_llm):
        """Test get_document_stats tool"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_init_agent.return_value = MagicMock()

            # Mock documents for stats
            mock_doc1 = MagicMock()
            mock_doc1.FileSize = 1024 * 1024 * 3  # 3 MB

            mock_doc2 = MagicMock()
            mock_doc2.FileSize = 1024 * 1024 * 2  # 2 MB

            # Setup db queries
            mock_query = MagicMock()
            mock_db.query.return_value = mock_query
            mock_query.count.side_effect = [10, 8, 150]  # total, completed, chunks
            mock_query.filter.return_value = mock_query
            mock_query.all.return_value = [mock_doc1, mock_doc2]

            service = AgentService(mock_db)
            stats_tool = next(tool for tool in service.tools if tool.name == "get_document_stats")

            result = stats_tool.func()

            assert "Total documents: 10" in result
            assert "Processed documents: 8" in result
            assert "Total chunks: 150" in result
            assert "5.00 MB" in result  # 3 + 2 MB
            assert "Average chunks" in result


class TestGetCurrentTimeTool:
    """Test get_current_time tool functionality"""

    @pytest.mark.unit
    def test_get_current_time(self, mock_db, mock_settings, mock_embedding_service, mock_llm):
        """Test get_current_time tool"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_init_agent.return_value = MagicMock()

            service = AgentService(mock_db)
            time_tool = next(tool for tool in service.tools if tool.name == "get_current_time")

            result = time_tool.func()

            assert "Current date and time:" in result
            # Should contain year
            assert str(datetime.now().year) in result


class TestAgentChat:
    """Test agent chat functionality"""

    @pytest.mark.unit
    def test_chat_success(self, mock_db, mock_settings, mock_embedding_service, mock_llm, mock_observability):
        """Test successful chat interaction"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            # Mock agent executor
            mock_agent = MagicMock()
            mock_init_agent.return_value = mock_agent

            # Mock agent response
            mock_agent.invoke.return_value = {
                "output": "The answer is 42 [Source: Guide.pdf, Chunk 10].",
                "intermediate_steps": [
                    (
                        MagicMock(tool="search_documents", tool_input="what is the answer"),
                        "Search results..."
                    )
                ]
            }

            service = AgentService(mock_db)
            response = service.chat("What is the answer?")

            assert "answer" in response
            assert "The answer is 42" in response["answer"]
            assert response["has_citations"] is True
            assert "search_documents" in response["tools_used"]
            assert len(response["steps"]) == 1
            assert "latency_ms" in response

            # Verify observability tracking
            mock_observability.log_metric.assert_called_once()

    @pytest.mark.unit
    def test_chat_without_citations_warning(self, mock_db, mock_settings, mock_embedding_service, mock_llm, mock_observability):
        """Test chat warns when search is used but no citations included"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_agent = MagicMock()
            mock_init_agent.return_value = mock_agent

            # Response without citations but using search
            mock_agent.invoke.return_value = {
                "output": "The answer is somewhere in the documents.",
                "intermediate_steps": [
                    (
                        MagicMock(tool="search_documents", tool_input="query"),
                        "Search results..."
                    )
                ]
            }

            service = AgentService(mock_db)
            response = service.chat("Test question")

            assert response["has_citations"] is False
            assert "WARNING" in response["answer"]
            assert response["citation_warning"] is not None

    @pytest.mark.unit
    def test_chat_with_list_tool_no_citation_warning(self, mock_db, mock_settings, mock_embedding_service, mock_llm, mock_observability):
        """Test chat doesn't warn about citations when only using list tool"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_agent = MagicMock()
            mock_init_agent.return_value = mock_agent

            # Response using list_documents (doesn't need citations)
            mock_agent.invoke.return_value = {
                "output": "Here are your documents: Document1.pdf, Document2.pdf",
                "intermediate_steps": [
                    (
                        MagicMock(tool="list_documents", tool_input=""),
                        "Available documents..."
                    )
                ]
            }

            service = AgentService(mock_db)
            response = service.chat("List documents")

            assert "WARNING" not in response["answer"]
            assert response["citation_warning"] is None

    @pytest.mark.unit
    def test_chat_error_handling(self, mock_db, mock_settings, mock_embedding_service, mock_llm, mock_observability):
        """Test chat error handling"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_agent = MagicMock()
            mock_init_agent.return_value = mock_agent

            # Agent raises error
            mock_agent.invoke.side_effect = Exception("LLM connection failed")

            service = AgentService(mock_db)
            response = service.chat("Test question")

            assert "error" in response["answer"].lower()
            assert len(response["steps"]) == 0
            assert "latency_ms" in response

            # Verify error metric logged
            mock_observability.log_metric.assert_called_with(
                "agent_chat_error", 1, {"provider": "ollama", "error": "LLM connection failed"}
            )

    @pytest.mark.unit
    def test_chat_with_conversation_history(self, mock_db, mock_settings, mock_embedding_service, mock_llm, mock_observability):
        """Test chat with conversation history (currently unused but parameter exists)"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_agent = MagicMock()
            mock_init_agent.return_value = mock_agent

            mock_agent.invoke.return_value = {
                "output": "Response based on history",
                "intermediate_steps": []
            }

            service = AgentService(mock_db)

            history = [
                {"role": "user", "content": "Previous question"},
                {"role": "assistant", "content": "Previous answer"}
            ]

            response = service.chat("Follow-up question", conversation_history=history)

            assert "answer" in response
            # Note: Current implementation doesn't use history, but parameter is accepted


class TestAgentIntegration:
    """Integration tests for AgentService"""

    @pytest.mark.integration
    def test_agent_workflow_with_citations(self, mock_db, mock_settings, mock_embedding_service, mock_llm, mock_observability):
        """Test complete agent workflow with search and citations"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_agent = MagicMock()
            mock_init_agent.return_value = mock_agent

            # Setup database with documents
            mock_embedding = MagicMock()
            mock_embedding.document_id = "doc-1"
            mock_embedding.chunk_index = 3
            mock_embedding.content = "Machine learning is a subset of AI."
            mock_embedding.chunk_metadata = '{"page": 5}'

            mock_document = MagicMock()
            mock_document.Id = "doc-1"
            mock_document.FileName = "AI_Book.pdf"

            mock_query = MagicMock()
            mock_db.query.return_value = mock_query
            mock_query.filter.return_value = mock_query
            mock_query.order_by.return_value = mock_query
            mock_query.limit.return_value = mock_query
            mock_query.all.return_value = [(mock_embedding, 0.1)]
            mock_query.first.return_value = mock_document

            # Mock agent to actually call search tool
            def invoke_with_search(input_dict):
                service = AgentService(mock_db)
                search_tool = next(t for t in service.tools if t.name == "search_documents")
                search_result = search_tool.func(input_dict["input"])

                return {
                    "output": "Machine learning is a subset of AI [Source: AI_Book.pdf, Chunk 3, Page 6].",
                    "intermediate_steps": [
                        (MagicMock(tool="search_documents", tool_input="machine learning"), search_result)
                    ]
                }

            mock_agent.invoke.side_effect = invoke_with_search

            service = AgentService(mock_db)
            response = service.chat("What is machine learning?")

            assert response["has_citations"] is True
            assert "AI_Book.pdf" in response["answer"]
            assert len(response["tools_used"]) > 0
            assert response["citation_warning"] is None

    @pytest.mark.integration
    @pytest.mark.slow
    def test_multiple_tool_usage(self, mock_db, mock_settings, mock_embedding_service, mock_llm, mock_observability):
        """Test agent using multiple tools in sequence"""
        with patch('app.services.agent_service.initialize_agent') as mock_init_agent:
            mock_agent = MagicMock()
            mock_init_agent.return_value = mock_agent

            # Mock response using both list and stats tools
            mock_agent.invoke.return_value = {
                "output": "You have 5 documents totaling 10 MB.",
                "intermediate_steps": [
                    (MagicMock(tool="get_document_stats", tool_input=""), "Stats: 5 docs, 10 MB"),
                    (MagicMock(tool="list_documents", tool_input=""), "Documents: Doc1, Doc2...")
                ]
            }

            service = AgentService(mock_db)
            response = service.chat("Tell me about my documents")

            assert len(response["steps"]) == 2
            assert len(response["tools_used"]) == 2
            assert "get_document_stats" in response["tools_used"]
            assert "list_documents" in response["tools_used"]
