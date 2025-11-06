"""Unit tests for EmbeddingService"""
import pytest
from unittest.mock import MagicMock, patch, call
from app.services.embedding_service import EmbeddingService


@pytest.fixture
def mock_settings():
    """Mock settings for testing"""
    with patch('app.services.embedding_service.settings') as mock:
        mock.ollama_base_url = "http://localhost:11434"
        mock.ollama_embedding_model = "nomic-embed-text"
        mock.openai_api_key = "test-key"
        mock.openai_embedding_model = "text-embedding-3-small"
        mock.anthropic_api_key = "test-key"
        yield mock


@pytest.fixture
def mock_observability():
    """Mock observability service"""
    with patch('app.services.embedding_service.observability') as mock:
        yield mock


class TestEmbeddingServiceInitialization:
    """Test embedding service initialization"""

    @pytest.mark.unit
    def test_init_ollama_provider(self, mock_settings):
        """Test initialization with Ollama provider"""
        with patch('app.services.embedding_service.ollama.Client') as mock_client:
            service = EmbeddingService(provider="ollama")

            assert service.provider == "ollama"
            assert service.model_name == "nomic-embed-text"
            mock_client.assert_called_once_with(host="http://localhost:11434")

    @pytest.mark.unit
    def test_init_openai_provider(self, mock_settings):
        """Test initialization with OpenAI provider"""
        with patch('app.services.embedding_service.OpenAIEmbeddings') as mock_embeddings:
            service = EmbeddingService(provider="openai")

            assert service.provider == "openai"
            mock_embeddings.assert_called_once_with(
                openai_api_key="test-key",
                model="text-embedding-3-small"
            )

    @pytest.mark.unit
    def test_init_openai_without_api_key(self, mock_settings):
        """Test initialization with OpenAI provider without API key raises error"""
        mock_settings.openai_api_key = None

        with pytest.raises(ValueError, match="OPENAI_API_KEY not set"):
            EmbeddingService(provider="openai")

    @pytest.mark.unit
    def test_init_anthropic_provider(self, mock_settings):
        """Test initialization with Anthropic provider (sentence-transformers fallback)"""
        with patch('app.services.embedding_service.SentenceTransformer') as mock_st:
            service = EmbeddingService(provider="anthropic")

            assert service.provider == "anthropic"
            mock_st.assert_called_once_with('all-MiniLM-L6-v2')

    @pytest.mark.unit
    def test_init_anthropic_without_api_key(self, mock_settings):
        """Test initialization with Anthropic provider without API key raises error"""
        mock_settings.anthropic_api_key = None

        with pytest.raises(ValueError, match="ANTHROPIC_API_KEY not set"):
            EmbeddingService(provider="anthropic")

    @pytest.mark.unit
    def test_init_unsupported_provider(self, mock_settings):
        """Test initialization with unsupported provider raises error"""
        with pytest.raises(ValueError, match="Unsupported provider: invalid"):
            EmbeddingService(provider="invalid")


class TestEmbedText:
    """Test embed_text method"""

    @pytest.mark.unit
    def test_embed_text_ollama(self, mock_settings, mock_observability):
        """Test embedding single text with Ollama"""
        with patch('app.services.embedding_service.ollama.Client') as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client
            mock_client.embeddings.return_value = {
                'embedding': [0.1, 0.2, 0.3] * 256
            }

            service = EmbeddingService(provider="ollama")
            embedding = service.embed_text("Test text")

            assert embedding == [0.1, 0.2, 0.3] * 256
            assert len(embedding) == 768
            mock_client.embeddings.assert_called_once_with(
                model="nomic-embed-text",
                prompt="Test text"
            )

    @pytest.mark.unit
    def test_embed_text_openai(self, mock_settings, mock_observability):
        """Test embedding single text with OpenAI"""
        with patch('app.services.embedding_service.OpenAIEmbeddings') as mock_embeddings_class:
            mock_embeddings = MagicMock()
            mock_embeddings_class.return_value = mock_embeddings
            mock_embeddings.embed_query.return_value = [0.4, 0.5, 0.6] * 512

            service = EmbeddingService(provider="openai")
            embedding = service.embed_text("Test text")

            assert embedding == [0.4, 0.5, 0.6] * 512
            assert len(embedding) == 1536
            mock_embeddings.embed_query.assert_called_once_with("Test text")

            # Verify cost tracking
            mock_observability.track_cost.assert_called_once()
            call_args = mock_observability.track_cost.call_args
            assert call_args[1]['provider'] == 'openai'
            assert call_args[1]['operation'] == 'embedding'

    @pytest.mark.unit
    def test_embed_text_anthropic(self, mock_settings, mock_observability):
        """Test embedding single text with Anthropic (sentence-transformers)"""
        with patch('app.services.embedding_service.SentenceTransformer') as mock_st_class:
            mock_model = MagicMock()
            mock_st_class.return_value = mock_model

            import numpy as np
            mock_model.encode.return_value = np.array([0.7, 0.8, 0.9] * 128)

            service = EmbeddingService(provider="anthropic")
            embedding = service.embed_text("Test text")

            assert len(embedding) == 384
            mock_model.encode.assert_called_once_with("Test text")

    @pytest.mark.unit
    def test_embed_text_error_handling(self, mock_settings, mock_observability):
        """Test error handling in embed_text"""
        with patch('app.services.embedding_service.ollama.Client') as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client
            mock_client.embeddings.side_effect = Exception("Connection error")

            service = EmbeddingService(provider="ollama")

            with pytest.raises(Exception, match="Connection error"):
                service.embed_text("Test text")


class TestEmbedDocuments:
    """Test embed_documents method"""

    @pytest.mark.unit
    def test_embed_documents_ollama_parallel(self, mock_settings, mock_observability):
        """Test embedding multiple texts with Ollama in parallel"""
        with patch('app.services.embedding_service.ollama.Client') as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client

            # Mock embeddings for each call
            mock_client.embeddings.side_effect = [
                {'embedding': [0.1] * 768},
                {'embedding': [0.2] * 768},
                {'embedding': [0.3] * 768}
            ]

            service = EmbeddingService(provider="ollama")
            texts = ["Text 1", "Text 2", "Text 3"]
            embeddings = service.embed_documents(texts)

            assert len(embeddings) == 3
            assert all(len(emb) == 768 for emb in embeddings)
            assert mock_client.embeddings.call_count == 3

            # Verify observability logging
            mock_observability.log_metric.assert_called_once_with(
                "embeddings_generated",
                3,
                {"provider": "ollama", "model": "nomic-embed-text"}
            )

    @pytest.mark.unit
    def test_embed_documents_openai(self, mock_settings, mock_observability):
        """Test embedding multiple texts with OpenAI"""
        with patch('app.services.embedding_service.OpenAIEmbeddings') as mock_embeddings_class:
            mock_embeddings = MagicMock()
            mock_embeddings_class.return_value = mock_embeddings
            mock_embeddings.embed_documents.return_value = [
                [0.1] * 1536,
                [0.2] * 1536
            ]

            service = EmbeddingService(provider="openai")
            texts = ["Text 1", "Text 2"]
            embeddings = service.embed_documents(texts)

            assert len(embeddings) == 2
            assert all(len(emb) == 1536 for emb in embeddings)
            mock_embeddings.embed_documents.assert_called_once_with(texts)

            # Verify cost tracking for batch
            mock_observability.track_cost.assert_called_once()
            call_args = mock_observability.track_cost.call_args
            assert call_args[1]['operation'] == 'embedding_batch'
            assert call_args[1]['metadata']['batch_size'] == 2

    @pytest.mark.unit
    def test_embed_documents_anthropic(self, mock_settings, mock_observability):
        """Test embedding multiple texts with Anthropic"""
        with patch('app.services.embedding_service.SentenceTransformer') as mock_st_class:
            mock_model = MagicMock()
            mock_st_class.return_value = mock_model

            import numpy as np
            mock_model.encode.side_effect = [
                np.array([0.1] * 384),
                np.array([0.2] * 384)
            ]

            service = EmbeddingService(provider="anthropic")
            texts = ["Text 1", "Text 2"]
            embeddings = service.embed_documents(texts)

            assert len(embeddings) == 2
            assert all(len(emb) == 384 for emb in embeddings)

    @pytest.mark.unit
    def test_embed_documents_empty_list(self, mock_settings, mock_observability):
        """Test embedding empty list returns empty list"""
        with patch('app.services.embedding_service.ollama.Client') as mock_client_class:
            service = EmbeddingService(provider="ollama")
            embeddings = service.embed_documents([])

            assert embeddings == []
            mock_observability.log_metric.assert_called_once_with(
                "embeddings_generated", 0, {"provider": "ollama", "model": "nomic-embed-text"}
            )

    @pytest.mark.unit
    def test_embed_documents_error_handling(self, mock_settings, mock_observability):
        """Test error handling in embed_documents"""
        with patch('app.services.embedding_service.ollama.Client') as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client
            mock_client.embeddings.side_effect = Exception("Connection error")

            service = EmbeddingService(provider="ollama")

            with pytest.raises(Exception, match="Connection error"):
                service.embed_documents(["Text 1"])


class TestGetEmbeddingDimension:
    """Test get_embedding_dimension method"""

    @pytest.mark.unit
    def test_get_embedding_dimension_ollama(self, mock_settings):
        """Test getting embedding dimension for Ollama"""
        with patch('app.services.embedding_service.ollama.Client'):
            service = EmbeddingService(provider="ollama")
            assert service.get_embedding_dimension() == 768

    @pytest.mark.unit
    def test_get_embedding_dimension_openai_small(self, mock_settings):
        """Test getting embedding dimension for OpenAI text-embedding-3-small"""
        mock_settings.openai_embedding_model = "text-embedding-3-small"

        with patch('app.services.embedding_service.OpenAIEmbeddings'):
            service = EmbeddingService(provider="openai")
            assert service.get_embedding_dimension() == 1536

    @pytest.mark.unit
    def test_get_embedding_dimension_openai_ada(self, mock_settings):
        """Test getting embedding dimension for OpenAI text-embedding-ada-002"""
        mock_settings.openai_embedding_model = "text-embedding-ada-002"

        with patch('app.services.embedding_service.OpenAIEmbeddings'):
            service = EmbeddingService(provider="openai")
            assert service.get_embedding_dimension() == 1536

    @pytest.mark.unit
    def test_get_embedding_dimension_anthropic(self, mock_settings):
        """Test getting embedding dimension for Anthropic (sentence-transformers)"""
        with patch('app.services.embedding_service.SentenceTransformer'):
            service = EmbeddingService(provider="anthropic")
            assert service.get_embedding_dimension() == 384


class TestEmbeddingServiceIntegration:
    """Integration tests for EmbeddingService"""

    @pytest.mark.integration
    @pytest.mark.slow
    def test_embed_multiple_texts_consistency(self, mock_settings, mock_observability):
        """Test that embedding the same text produces consistent results"""
        with patch('app.services.embedding_service.ollama.Client') as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client
            mock_client.embeddings.return_value = {'embedding': [0.5] * 768}

            service = EmbeddingService(provider="ollama")

            # Embed same text multiple times
            embedding1 = service.embed_text("Consistent text")
            embedding2 = service.embed_text("Consistent text")

            assert embedding1 == embedding2

    @pytest.mark.integration
    def test_batch_vs_single_embedding(self, mock_settings, mock_observability):
        """Test that batch embedding produces same results as individual embeddings"""
        with patch('app.services.embedding_service.ollama.Client') as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client
            mock_client.embeddings.side_effect = [
                {'embedding': [0.1] * 768},
                {'embedding': [0.2] * 768},
                {'embedding': [0.1] * 768},
                {'embedding': [0.2] * 768}
            ]

            service = EmbeddingService(provider="ollama")

            texts = ["Text 1", "Text 2"]

            # Get individual embeddings
            individual_embeddings = [service.embed_text(text) for text in texts]

            # Get batch embeddings
            batch_embeddings = service.embed_documents(texts)

            assert len(individual_embeddings) == len(batch_embeddings)
            assert individual_embeddings == batch_embeddings
