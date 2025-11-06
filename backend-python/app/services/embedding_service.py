from typing import List, Optional
import logging
import ollama
import tiktoken
from concurrent.futures import ThreadPoolExecutor, as_completed

from langchain_openai import OpenAIEmbeddings
from langsmith import traceable

from app.config import settings
from app.services.observability_service import observability

logger = logging.getLogger(__name__)


class EmbeddingService:
    def __init__(self, provider: str = "openai"):
        """Initialize embedding service with specified provider."""
        self.provider = provider

        if provider == "ollama":
            # Use Ollama with local GPU-accelerated models
            self.ollama_client = ollama.Client(host=settings.ollama_base_url)
            self.model_name = settings.ollama_embedding_model
            logger.info(f"Using Ollama embeddings with model: {self.model_name}")
        elif provider == "openai":
            if not settings.openai_api_key:
                raise ValueError("OPENAI_API_KEY not set")
            self.embeddings = OpenAIEmbeddings(
                openai_api_key=settings.openai_api_key,
                model=settings.openai_embedding_model
            )
        elif provider == "anthropic":
            if not settings.anthropic_api_key:
                raise ValueError("ANTHROPIC_API_KEY not set")
            # Note: Anthropic doesn't have native embeddings yet,
            # using sentence-transformers as fallback
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer('all-MiniLM-L6-v2')
        else:
            raise ValueError(f"Unsupported provider: {provider}")

    @traceable(name="embed_text", run_type="embedding")
    def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a single text."""
        try:
            # Estimate token count for cost tracking
            token_count = len(text.split())  # Simple estimation

            if self.provider == "ollama":
                response = self.ollama_client.embeddings(
                    model=self.model_name,
                    prompt=text
                )
                embedding = response['embedding']
                # Ollama is free (local)
            elif self.provider == "openai":
                embedding = self.embeddings.embed_query(text)
                # Track cost for OpenAI
                observability.track_cost(
                    provider="openai",
                    model=settings.openai_embedding_model,
                    operation="embedding",
                    input_tokens=token_count,
                    output_tokens=0,
                    metadata={"text_length": len(text)}
                )
            else:
                embedding = self.model.encode(text).tolist()

            return embedding

        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            raise

    @traceable(name="embed_documents", run_type="embedding")
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts."""
        try:
            # Estimate token count for cost tracking
            total_tokens = sum(len(text.split()) for text in texts)
            total_chars = sum(len(text) for text in texts)

            if self.provider == "ollama":
                # Process embeddings in parallel for much faster performance
                def get_embedding(text):
                    response = self.ollama_client.embeddings(
                        model=self.model_name,
                        prompt=text
                    )
                    return response['embedding']

                # Use ThreadPoolExecutor for parallel requests (max 10 concurrent)
                embeddings = [None] * len(texts)
                with ThreadPoolExecutor(max_workers=10) as executor:
                    future_to_idx = {executor.submit(get_embedding, text): idx
                                    for idx, text in enumerate(texts)}

                    for future in as_completed(future_to_idx):
                        idx = future_to_idx[future]
                        embeddings[idx] = future.result()

                logger.info(f"Generated {len(embeddings)} embeddings using Ollama GPU (parallel)")
            elif self.provider == "openai":
                embeddings = self.embeddings.embed_documents(texts)
                # Track cost for OpenAI batch embeddings
                observability.track_cost(
                    provider="openai",
                    model=settings.openai_embedding_model,
                    operation="embedding_batch",
                    input_tokens=total_tokens,
                    output_tokens=0,
                    metadata={
                        "batch_size": len(texts),
                        "total_chars": total_chars
                    }
                )
            else:
                embeddings = [self.model.encode(text).tolist() for text in texts]

            logger.info(f"Generated {len(embeddings)} embeddings")

            # Log performance metric
            observability.log_metric("embeddings_generated", len(embeddings), {
                "provider": self.provider,
                "model": self.model_name if self.provider == "ollama" else settings.openai_embedding_model
            })

            return embeddings

        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            raise

    def get_embedding_dimension(self) -> int:
        """Return the dimension of embeddings."""
        if self.provider == "ollama":
            return 768  # nomic-embed-text dimension
        elif self.provider == "openai":
            if settings.openai_embedding_model == "text-embedding-3-small":
                return 1536
            elif settings.openai_embedding_model == "text-embedding-ada-002":
                return 1536
        return 384  # sentence-transformers default
