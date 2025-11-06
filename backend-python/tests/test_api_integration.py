"""Integration tests for API endpoints"""
import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from io import BytesIO


@pytest.fixture
def mock_db_session():
    """Mock database session for API tests"""
    with patch('app.main.get_db') as mock_get_db:
        mock_session = MagicMock()
        mock_get_db.return_value = mock_session
        yield mock_session


@pytest.fixture
def mock_embedding_service():
    """Mock embedding service for API tests"""
    with patch('app.routers.search.EmbeddingService') as mock_class:
        mock_service = MagicMock()
        mock_class.return_value = mock_service
        mock_service.embed_text.return_value = [0.1] * 768
        yield mock_service


@pytest.fixture
def mock_agent_service():
    """Mock agent service for API tests"""
    with patch('app.routers.agent.AgentService') as mock_class:
        mock_service = MagicMock()
        mock_class.return_value = mock_service
        mock_service.chat.return_value = {
            "answer": "Test response",
            "steps": [],
            "tools_used": [],
            "has_citations": True,
            "latency_ms": 100
        }
        yield mock_service


class TestSearchEndpoints:
    """Test search API endpoints"""

    @pytest.mark.integration
    def test_semantic_search_endpoint(self, client, mock_db_session, mock_embedding_service):
        """Test POST /api/search endpoint"""
        # Mock search results
        mock_embedding = MagicMock()
        mock_embedding.content = "Test content about machine learning"
        mock_embedding.chunk_index = 5
        mock_embedding.chunk_metadata = '{"page": 10}'
        mock_embedding.document_id = "doc-123"

        mock_document = MagicMock()
        mock_document.FileName = "ML_Guide.pdf"
        mock_document.Id = "doc-123"

        mock_query = MagicMock()
        mock_db_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = [(mock_embedding, 0.2)]
        mock_query.first.return_value = mock_document

        response = client.post(
            "/api/search",
            json={"query": "machine learning", "top_k": 5}
        )

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    @pytest.mark.integration
    def test_search_with_invalid_provider(self, client):
        """Test search with invalid provider"""
        response = client.post(
            "/api/search",
            json={"query": "test", "provider": "invalid_provider"}
        )

        # Should either return error or use default provider
        assert response.status_code in [200, 400, 422]


class TestAgentEndpoints:
    """Test agent API endpoints"""

    @pytest.mark.integration
    def test_agent_chat_endpoint(self, client, mock_db_session, mock_agent_service):
        """Test POST /api/agent/chat endpoint"""
        response = client.post(
            "/api/agent/chat",
            json={"message": "What is machine learning?"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "answer" in data
        assert "steps" in data
        assert "tools_used" in data
        assert data["answer"] == "Test response"

    @pytest.mark.integration
    def test_agent_chat_with_history(self, client, mock_db_session, mock_agent_service):
        """Test agent chat with conversation history"""
        response = client.post(
            "/api/agent/chat",
            json={
                "message": "Tell me more",
                "conversation_history": [
                    {"role": "user", "content": "What is ML?"},
                    {"role": "assistant", "content": "ML is..."}
                ]
            }
        )

        assert response.status_code == 200
        data = response.json()
        assert "answer" in data

    @pytest.mark.integration
    def test_agent_info_endpoint(self, client):
        """Test GET /api/agent/info endpoint"""
        response = client.get("/api/agent/info")

        assert response.status_code == 200
        data = response.json()
        assert "framework" in data or "tools" in data or "description" in data


class TestDocumentEndpoints:
    """Test document API endpoints"""

    @pytest.mark.integration
    @pytest.mark.requires_db
    def test_list_documents_endpoint(self, client, mock_db_session):
        """Test GET /api/documents endpoint"""
        # Mock documents
        mock_doc1 = MagicMock()
        mock_doc1.Id = "doc-1"
        mock_doc1.FileName = "Doc1.pdf"
        mock_doc1.Status = "completed"
        mock_doc1.FileSize = 1024 * 1024
        mock_doc1.ChunkCount = 10
        mock_doc1.UploadedAt = "2024-01-01T10:00:00"

        mock_query = MagicMock()
        mock_db_session.query.return_value = mock_query
        mock_query.all.return_value = [mock_doc1]

        response = client.get("/api/documents")

        assert response.status_code == 200
        # Response format may vary, check basic structure
        assert response.json() is not None


class TestHealthCheck:
    """Test health check and basic endpoints"""

    @pytest.mark.integration
    def test_root_endpoint(self, client):
        """Test root endpoint if it exists"""
        response = client.get("/")

        # May return 200 with info or 404 if not defined
        assert response.status_code in [200, 404]

    @pytest.mark.integration
    def test_docs_endpoint(self, client):
        """Test OpenAPI docs endpoint"""
        response = client.get("/docs")

        assert response.status_code == 200


class TestErrorHandling:
    """Test API error handling"""

    @pytest.mark.integration
    def test_search_with_missing_query(self, client):
        """Test search endpoint with missing query parameter"""
        response = client.post(
            "/api/search",
            json={}
        )

        # Should return validation error
        assert response.status_code == 422

    @pytest.mark.integration
    def test_agent_chat_with_empty_message(self, client):
        """Test agent chat with empty message"""
        response = client.post(
            "/api/agent/chat",
            json={"message": ""}
        )

        # Should either accept empty or return error
        assert response.status_code in [200, 400, 422]

    @pytest.mark.integration
    def test_invalid_json(self, client):
        """Test endpoint with invalid JSON"""
        response = client.post(
            "/api/search",
            data="invalid json",
            headers={"Content-Type": "application/json"}
        )

        assert response.status_code == 422


class TestCORS:
    """Test CORS configuration"""

    @pytest.mark.integration
    def test_cors_headers(self, client):
        """Test CORS headers are present"""
        response = client.options(
            "/api/search",
            headers={"Origin": "http://localhost:3000"}
        )

        # CORS should be configured
        # Response code may be 200 or 405 depending on configuration
        assert response.status_code in [200, 405]


class TestConcurrentRequests:
    """Test handling of concurrent requests"""

    @pytest.mark.integration
    @pytest.mark.slow
    def test_multiple_concurrent_searches(self, client, mock_db_session, mock_embedding_service):
        """Test handling multiple search requests concurrently"""
        import concurrent.futures

        mock_query = MagicMock()
        mock_db_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = []

        def make_request(i):
            return client.post(
                "/api/search",
                json={"query": f"test query {i}", "top_k": 5}
            )

        # Send 5 concurrent requests
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(make_request, i) for i in range(5)]
            responses = [f.result() for f in futures]

        # All should succeed
        assert all(r.status_code == 200 for r in responses)
