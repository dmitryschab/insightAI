"""Pytest configuration and shared fixtures"""
import os
import pytest
from typing import Generator
from unittest.mock import MagicMock, AsyncMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from fastapi.testclient import TestClient

# Set test environment variables
os.environ["TESTING"] = "true"
os.environ["POSTGRES_DB"] = "test_insightai"
os.environ["LANGCHAIN_TRACING_V2"] = "false"


@pytest.fixture(scope="session")
def test_db_url() -> str:
    """Test database URL"""
    return "sqlite:///./test.db"


@pytest.fixture(scope="function")
def db_session(test_db_url: str) -> Generator[Session, None, None]:
    """Create a test database session"""
    from app.database import Base

    engine = create_engine(test_db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def mock_llm():
    """Mock LLM for testing"""
    mock = MagicMock()
    mock.invoke = MagicMock(return_value="This is a test response from the LLM")
    mock.ainvoke = AsyncMock(return_value="This is a test async response from the LLM")
    return mock


@pytest.fixture(scope="function")
def mock_embeddings():
    """Mock embeddings service"""
    mock = MagicMock()
    mock.embed_query = MagicMock(return_value=[0.1] * 768)
    mock.embed_documents = MagicMock(return_value=[[0.1] * 768, [0.2] * 768])
    return mock


@pytest.fixture(scope="function")
def mock_ollama_client():
    """Mock Ollama client"""
    mock = MagicMock()
    mock.embeddings = MagicMock(return_value={"embedding": [0.1] * 768})
    mock.chat = MagicMock(return_value={"message": {"content": "Test response"}})
    return mock


@pytest.fixture
def sample_document_chunks():
    """Sample document chunks for testing"""
    return [
        {
            "content": "Machine learning is a subset of artificial intelligence.",
            "chunk_index": 0,
            "metadata": {"page": 1, "source": "test.pdf"},
            "page_number": 1
        },
        {
            "content": "Deep learning uses neural networks with multiple layers.",
            "chunk_index": 1,
            "metadata": {"page": 2, "source": "test.pdf"},
            "page_number": 2
        }
    ]


@pytest.fixture
def sample_embeddings():
    """Sample embeddings for testing"""
    return [[0.1, 0.2, 0.3] * 256, [0.4, 0.5, 0.6] * 256]


@pytest.fixture
def mock_config():
    """Mock configuration"""
    from unittest.mock import MagicMock

    config = MagicMock()
    config.database_url = "sqlite:///./test.db"
    config.llm_provider = "ollama"
    config.ollama_base_url = "http://localhost:11434"
    config.ollama_model = "qwen2.5:7b"
    config.embedding_provider = "ollama"
    config.embedding_model = "nomic-embed-text"
    config.chunk_size = 1000
    config.chunk_overlap = 200
    config.top_k_results = 5
    config.enable_langsmith = False

    return config


@pytest.fixture
def client():
    """FastAPI test client"""
    from app.main import app
    return TestClient(app)
