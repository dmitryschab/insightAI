from typing import List, Optional
import logging
import ollama

from app.config import settings

logger = logging.getLogger(__name__)


class LLMService:
    def __init__(self, provider: str = "ollama"):
        """Initialize LLM service with specified provider."""
        self.provider = provider

        if provider == "ollama":
            self.ollama_client = ollama.Client(host=settings.ollama_base_url)
            self.model_name = settings.ollama_model
            logger.info(f"Using Ollama LLM with model: {self.model_name}")
        else:
            raise ValueError(f"Unsupported provider: {provider}")

    def generate_answer(self, query: str, context_chunks: List[str], system_prompt: Optional[str] = None) -> str:
        """Generate answer using retrieved context chunks."""
        try:
            # Build context from chunks
            context = "\n\n".join([f"[Context {i+1}]\n{chunk}" for i, chunk in enumerate(context_chunks)])

            # Default system prompt for RAG
            if not system_prompt:
                system_prompt = """You are a helpful AI assistant that answers questions based on the provided context from documents.
Your task is to:
1. Analyze the context provided
2. Answer the user's question accurately based on the context
3. If the context doesn't contain enough information, say so
4. Be concise but comprehensive
5. Quote relevant parts when appropriate"""

            # Build the prompt
            user_prompt = f"""Context from documents:
{context}

Question: {query}

Please provide a comprehensive answer based on the context above."""

            # Generate response using Ollama
            logger.info(f"Generating answer for query: {query[:50]}...")

            response = self.ollama_client.chat(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                options={
                    "temperature": 0.7,
                    "num_ctx": 8192,  # Context window
                }
            )

            answer = response['message']['content']
            logger.info(f"Generated answer of {len(answer)} characters")

            return answer

        except Exception as e:
            logger.error(f"Error generating answer: {e}")
            raise

    def stream_answer(self, query: str, context_chunks: List[str], system_prompt: Optional[str] = None):
        """Stream answer generation for real-time responses."""
        try:
            # Build context from chunks
            context = "\n\n".join([f"[Context {i+1}]\n{chunk}" for i, chunk in enumerate(context_chunks)])

            # Default system prompt for RAG
            if not system_prompt:
                system_prompt = """You are a helpful AI assistant that answers questions based on the provided context from documents.
Your task is to:
1. Analyze the context provided
2. Answer the user's question accurately based on the context
3. If the context doesn't contain enough information, say so
4. Be concise but comprehensive
5. Quote relevant parts when appropriate"""

            # Build the prompt
            user_prompt = f"""Context from documents:
{context}

Question: {query}

Please provide a comprehensive answer based on the context above."""

            # Stream response using Ollama
            logger.info(f"Streaming answer for query: {query[:50]}...")

            stream = self.ollama_client.chat(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                stream=True,
                options={
                    "temperature": 0.7,
                    "num_ctx": 8192,
                }
            )

            for chunk in stream:
                if 'message' in chunk and 'content' in chunk['message']:
                    yield chunk['message']['content']

        except Exception as e:
            logger.error(f"Error streaming answer: {e}")
            raise
