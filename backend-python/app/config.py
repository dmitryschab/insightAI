from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://insightai_user:insightai_pass@localhost:5432/insightai"

    # OpenAI
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4-turbo-preview"
    openai_embedding_model: str = "text-embedding-3-small"

    # Anthropic
    anthropic_api_key: Optional[str] = None
    anthropic_model: str = "claude-3-5-haiku-20241022"

    # Ollama (Local LLM with GPU)
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "qwen2.5:7b"
    ollama_embedding_model: str = "nomic-embed-text:latest"
    use_ollama: bool = True  # Set to True to use Ollama instead of OpenAI

    # LangSmith (Observability)
    langchain_tracing_v2: bool = False
    langchain_api_key: Optional[str] = None
    langchain_project: str = "insightai"
    langsmith_workspace_id: Optional[str] = None

    # Chunking settings
    chunk_size: int = 1000
    chunk_overlap: int = 200

    # Vector search
    top_k_results: int = 5

    # Graph RAG Settings
    enable_graph_rag: bool = True
    enable_entity_extraction: bool = True
    spacy_model: str = "en_core_web_lg"
    use_llm_entity_fallback: bool = True
    entity_similarity_threshold: float = 0.85

    # Hybrid retrieval weights (should sum to ~1.0)
    hybrid_vector_weight: float = 0.5
    hybrid_graph_weight: float = 0.3
    hybrid_keyword_weight: float = 0.2

    # Graph construction settings
    min_relationship_confidence: float = 0.3  # Lowered from 0.6 to allow more relationships
    max_graph_traversal_depth: int = 3
    community_detection_algorithm: str = "louvain"  # or "leiden", "label_propagation"

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
