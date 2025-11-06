"""Centralized prompt management with versioning and caching"""
import os
import yaml
import logging
from typing import Dict, List, Optional, Any
from pathlib import Path
from datetime import datetime
from functools import lru_cache

logger = logging.getLogger(__name__)


class PromptManager:
    """
    Manages prompts with versioning, caching, and template rendering.

    Features:
    - Load prompts from YAML files
    - Version management
    - LRU caching for performance
    - Template variable substitution
    - Performance tracking
    - Rollback capability
    """

    def __init__(self, library_path: str = None):
        """
        Initialize PromptManager.

        Args:
            library_path: Path to prompts library directory.
                         Defaults to prompts/library/
        """
        if library_path is None:
            base_dir = Path(__file__).parent
            library_path = base_dir / "library"

        self.library_path = Path(library_path)
        self._cache: Dict[str, Dict[str, Any]] = {}

        logger.info(f"PromptManager initialized with library: {self.library_path}")

    @lru_cache(maxsize=128)
    def get(
        self,
        category: str,
        name: str = None,
        version: str = "latest"
    ) -> Dict[str, Any]:
        """
        Load a prompt by category and version.

        Args:
            category: Prompt category (agent, rag, judge, tools)
            name: Specific prompt name (optional, uses category default)
            version: Version to load ("latest", "1.0.0", etc.)

        Returns:
            Dict with prompt data including content and config

        Examples:
            >>> pm = PromptManager()
            >>> agent_prompt = pm.get("agent", version="1.0.0")
            >>> judge_prompt = pm.get("judge", name="hallucination", version="latest")
        """
        cache_key = f"{category}:{name}:{version}"

        # Check cache first
        if cache_key in self._cache:
            logger.debug(f"Cache hit for {cache_key}")
            return self._cache[cache_key]

        # Find prompt file
        category_path = self.library_path / category
        if not category_path.exists():
            raise ValueError(f"Category not found: {category}")

        # Get version file
        if version == "latest":
            prompt_file = self._get_latest_version(category_path, name)
        else:
            # Look for specific version
            pattern = f"{name}_v{version}" if name else f"*_v{version}"
            matches = list(category_path.glob(f"{pattern}.yaml"))
            if not matches:
                raise ValueError(f"Version {version} not found for {category}/{name}")
            prompt_file = matches[0]

        # Load YAML
        with open(prompt_file, 'r') as f:
            prompt_data = yaml.safe_load(f)

        logger.info(f"Loaded prompt: {category}/{name} v{prompt_data.get('version')}")

        # Cache it
        self._cache[cache_key] = prompt_data

        return prompt_data

    def _get_latest_version(self, category_path: Path, name: str = None) -> Path:
        """Get the latest version file for a category/name"""
        pattern = f"{name}_v*.yaml" if name else "*_v*.yaml"
        files = list(category_path.glob(pattern))

        if not files:
            raise ValueError(f"No prompts found in {category_path}")

        # Sort by version number (assumes format: name_vX.Y.Z.yaml)
        def extract_version(filepath: Path) -> tuple:
            stem = filepath.stem  # e.g., "system_v1.0.0"
            version_str = stem.split('_v')[-1]  # "1.0.0"
            return tuple(map(int, version_str.split('.')))

        latest = max(files, key=extract_version)
        return latest

    def render(self, prompt_data: Dict[str, Any], variables: Dict[str, str]) -> str:
        """
        Render prompt with variable substitution.

        Args:
            prompt_data: Prompt data from get()
            variables: Variables to substitute (e.g., {"question": "...", "context": "..."})

        Returns:
            Rendered prompt string

        Example:
            >>> prompt_data = pm.get("judge", "answer_quality")
            >>> rendered = pm.render(prompt_data, {
            ...     "question": "What is ML?",
            ...     "ai_answer": "ML is...",
            ...     "ground_truth": "Machine learning is...",
            ...     "context": "Retrieved docs..."
            ... })
        """
        template = prompt_data.get("prompt", "")

        # Simple variable substitution
        rendered = template.format(**variables)

        return rendered

    def list_versions(self, category: str, name: str = None) -> List[Dict[str, Any]]:
        """
        List all available versions for a category/name.

        Returns:
            List of version info dicts with version, status, created_at
        """
        category_path = self.library_path / category
        pattern = f"{name}_v*.yaml" if name else "*_v*.yaml"
        files = sorted(category_path.glob(pattern))

        versions = []
        for file_path in files:
            with open(file_path, 'r') as f:
                data = yaml.safe_load(f)
                versions.append({
                    "version": data.get("version"),
                    "name": data.get("name"),
                    "status": data.get("status"),
                    "created_at": data.get("created_at"),
                    "file": file_path.name
                })

        return versions

    def get_config(self, prompt_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract LLM configuration from prompt data.

        Returns:
            Dict with temperature, max_tokens, etc.
        """
        return prompt_data.get("config", {})

    def update_performance(
        self,
        category: str,
        name: str,
        version: str,
        metrics: Dict[str, float]
    ) -> None:
        """
        Update performance metrics for a prompt version.

        Args:
            category: Prompt category
            name: Prompt name
            version: Version string
            metrics: Dict of metrics to update (e.g., {"avg_latency_ms": 150})
        """
        # Find the prompt file
        category_path = self.library_path / category
        pattern = f"{name}_v{version}"
        files = list(category_path.glob(f"{pattern}.yaml"))

        if not files:
            logger.warning(f"Prompt not found for performance update: {category}/{name} v{version}")
            return

        prompt_file = files[0]

        # Load, update, save
        with open(prompt_file, 'r') as f:
            data = yaml.safe_load(f)

        if "performance" not in data:
            data["performance"] = {}

        data["performance"].update(metrics)
        data["performance"]["last_updated"] = datetime.now().isoformat()

        with open(prompt_file, 'w') as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False)

        logger.info(f"Updated performance metrics for {category}/{name} v{version}")

        # Invalidate cache
        cache_key = f"{category}:{name}:{version}"
        if cache_key in self._cache:
            del self._cache[cache_key]

    def compare_versions(
        self,
        category: str,
        name: str,
        version1: str,
        version2: str
    ) -> Dict[str, Any]:
        """
        Compare two prompt versions.

        Returns:
            Dict with diff info and performance comparison
        """
        v1_data = self.get(category, name, version1)
        v2_data = self.get(category, name, version2)

        comparison = {
            "version1": {
                "version": v1_data.get("version"),
                "status": v1_data.get("status"),
                "performance": v1_data.get("performance", {}),
                "config": v1_data.get("config", {})
            },
            "version2": {
                "version": v2_data.get("version"),
                "status": v2_data.get("status"),
                "performance": v2_data.get("performance", {}),
                "config": v2_data.get("config", {})
            },
            "prompt_diff": {
                "v1_length": len(v1_data.get("prompt", "")),
                "v2_length": len(v2_data.get("prompt", "")),
                "length_change": len(v2_data.get("prompt", "")) - len(v1_data.get("prompt", ""))
            }
        }

        return comparison

    def clear_cache(self) -> None:
        """Clear the prompt cache"""
        self._cache.clear()
        self.get.cache_clear()  # Clear LRU cache
        logger.info("Prompt cache cleared")


# Singleton instance
_prompt_manager = None

def get_prompt_manager() -> PromptManager:
    """Get or create singleton PromptManager instance"""
    global _prompt_manager
    if _prompt_manager is None:
        _prompt_manager = PromptManager()
    return _prompt_manager
