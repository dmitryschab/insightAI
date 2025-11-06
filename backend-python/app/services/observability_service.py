"""
Observability service for tracking AI operations with LangSmith.

Features:
- LangSmith tracing integration
- Cost tracking for API calls
- Latency monitoring
- Custom metrics and logging
"""

import logging
import time
from typing import Dict, Any, Optional, Callable
from functools import wraps
from datetime import datetime
import os

from langsmith import Client
from langsmith.run_helpers import traceable
from app.config import settings

logger = logging.getLogger(__name__)


class ObservabilityService:
    """Service for tracking AI operations and metrics."""

    def __init__(self):
        self.enabled = settings.langchain_tracing_v2
        self.client = None

        if self.enabled and settings.langchain_api_key:
            try:
                # Set environment variables for LangSmith
                os.environ["LANGCHAIN_TRACING_V2"] = str(self.enabled).lower()
                os.environ["LANGCHAIN_API_KEY"] = settings.langchain_api_key
                os.environ["LANGCHAIN_PROJECT"] = settings.langchain_project

                # Set workspace ID if provided
                if settings.langsmith_workspace_id:
                    os.environ["LANGSMITH_WORKSPACE_ID"] = settings.langsmith_workspace_id
                    logger.info(f"🔧 LangSmith Workspace ID: {settings.langsmith_workspace_id[:20]}...")

                self.client = Client()
                logger.info(f"✅ LangSmith observability enabled (Project: {settings.langchain_project})")
            except Exception as e:
                logger.warning(f"Failed to initialize LangSmith: {e}. Observability disabled.")
                self.enabled = False
        else:
            logger.info("ℹ️  LangSmith observability disabled (set LANGCHAIN_TRACING_V2=true and LANGCHAIN_API_KEY)")

    def track_operation(
        self,
        operation_name: str,
        operation_type: str = "generic",
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Decorator to track operation execution time, success/failure, and custom metrics.

        Args:
            operation_name: Name of the operation (e.g., "document_processing")
            operation_type: Type of operation (e.g., "embedding", "search", "agent")
            metadata: Additional metadata to log
        """
        def decorator(func: Callable):
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                start_time = time.time()
                success = False
                error_msg = None
                result = None

                try:
                    result = await func(*args, **kwargs)
                    success = True
                    return result
                except Exception as e:
                    error_msg = str(e)
                    logger.error(f"Operation '{operation_name}' failed: {e}")
                    raise
                finally:
                    latency_ms = (time.time() - start_time) * 1000
                    self._log_operation(
                        operation_name=operation_name,
                        operation_type=operation_type,
                        latency_ms=latency_ms,
                        success=success,
                        error_msg=error_msg,
                        metadata=metadata,
                        result=result
                    )

            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                start_time = time.time()
                success = False
                error_msg = None
                result = None

                try:
                    result = func(*args, **kwargs)
                    success = True
                    return result
                except Exception as e:
                    error_msg = str(e)
                    logger.error(f"Operation '{operation_name}' failed: {e}")
                    raise
                finally:
                    latency_ms = (time.time() - start_time) * 1000
                    self._log_operation(
                        operation_name=operation_name,
                        operation_type=operation_type,
                        latency_ms=latency_ms,
                        success=success,
                        error_msg=error_msg,
                        metadata=metadata,
                        result=result
                    )

            # Return appropriate wrapper based on function type
            import asyncio
            if asyncio.iscoroutinefunction(func):
                return async_wrapper
            return sync_wrapper

        return decorator

    def _log_operation(
        self,
        operation_name: str,
        operation_type: str,
        latency_ms: float,
        success: bool,
        error_msg: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        result: Any = None
    ):
        """Log operation metrics."""
        status = "✅ SUCCESS" if success else "❌ FAILED"

        log_data = {
            "timestamp": datetime.now().isoformat(),
            "operation": operation_name,
            "type": operation_type,
            "latency_ms": round(latency_ms, 2),
            "status": status,
        }

        if metadata:
            log_data.update(metadata)

        if error_msg:
            log_data["error"] = error_msg

        logger.info(f"📊 {status} | {operation_name} | {latency_ms:.2f}ms | {log_data}")

    def track_cost(
        self,
        provider: str,
        model: str,
        operation: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Track API costs for LLM operations.

        Args:
            provider: AI provider (openai, anthropic, ollama)
            model: Model name
            operation: Operation type (embedding, chat, completion)
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens
            metadata: Additional metadata

        Returns:
            Dict with cost information
        """
        # Cost per 1M tokens (as of 2024)
        PRICING = {
            "openai": {
                "gpt-4-turbo-preview": {"input": 10.0, "output": 30.0},
                "gpt-3.5-turbo": {"input": 0.5, "output": 1.5},
                "text-embedding-3-small": {"input": 0.02, "output": 0.0},
                "text-embedding-3-large": {"input": 0.13, "output": 0.0},
            },
            "anthropic": {
                "claude-3-5-sonnet-20241022": {"input": 3.0, "output": 15.0},
                "claude-3-5-haiku-20241022": {"input": 0.8, "output": 4.0},
                "claude-3-opus-20240229": {"input": 15.0, "output": 75.0},
            },
            "ollama": {
                "default": {"input": 0.0, "output": 0.0}  # Local, free
            }
        }

        # Calculate cost
        provider_pricing = PRICING.get(provider.lower(), {})
        model_pricing = provider_pricing.get(model, {"input": 0.0, "output": 0.0})

        input_cost = (input_tokens / 1_000_000) * model_pricing["input"]
        output_cost = (output_tokens / 1_000_000) * model_pricing["output"]
        total_cost = input_cost + output_cost

        cost_data = {
            "timestamp": datetime.now().isoformat(),
            "provider": provider,
            "model": model,
            "operation": operation,
            "tokens": {
                "input": input_tokens,
                "output": output_tokens,
                "total": input_tokens + output_tokens
            },
            "cost_usd": {
                "input": round(input_cost, 6),
                "output": round(output_cost, 6),
                "total": round(total_cost, 6)
            }
        }

        if metadata:
            cost_data["metadata"] = metadata

        # Log cost information
        logger.info(
            f"💰 COST | {provider}/{model} | "
            f"Tokens: {input_tokens + output_tokens} | "
            f"Cost: ${total_cost:.6f}"
        )

        # Send to LangSmith if enabled
        if self.enabled and self.client:
            try:
                self.client.create_feedback(
                    run_id=None,  # Will be attached to current run
                    key="cost_tracking",
                    score=total_cost,
                    value=cost_data
                )
            except Exception as e:
                logger.debug(f"Failed to send cost data to LangSmith: {e}")

        return cost_data

    def log_metric(self, metric_name: str, value: float, tags: Optional[Dict[str, str]] = None):
        """
        Log a custom metric.

        Args:
            metric_name: Name of the metric
            value: Metric value
            tags: Optional tags for filtering
        """
        metric_data = {
            "timestamp": datetime.now().isoformat(),
            "metric": metric_name,
            "value": value,
            "tags": tags or {}
        }

        logger.info(f"📈 METRIC | {metric_name} = {value} | {metric_data}")

        if self.enabled and self.client:
            try:
                self.client.create_feedback(
                    run_id=None,
                    key=f"metric_{metric_name}",
                    score=value,
                    value=metric_data
                )
            except Exception as e:
                logger.debug(f"Failed to send metric to LangSmith: {e}")


# Global instance
observability = ObservabilityService()


# Decorator for easy use
def track(operation_name: str, operation_type: str = "generic", **metadata):
    """Convenience decorator for tracking operations."""
    return observability.track_operation(operation_name, operation_type, metadata)
