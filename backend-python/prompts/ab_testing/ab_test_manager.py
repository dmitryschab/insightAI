"""A/B testing framework for prompt versions"""
import yaml
import random
import logging
from typing import Dict, List, Optional, Any
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, asdict
from scipy import stats

logger = logging.getLogger(__name__)


@dataclass
class ABTestResult:
    """Single A/B test result"""
    variant: str  # "A" or "B"
    prompt_version: str
    metric_value: float
    latency_ms: float
    timestamp: str
    test_id: str
    additional_metrics: Dict[str, Any] = None


@dataclass
class ABTestConfig:
    """A/B test configuration"""
    test_id: str
    name: str
    category: str
    variant_a: str  # version string
    variant_b: str  # version string
    metric: str  # Primary metric to compare (e.g., "correctness_score")
    traffic_split: float = 0.5  # Proportion for variant A
    min_samples: int = 30  # Minimum samples before determining winner
    confidence_level: float = 0.95  # For statistical significance
    status: str = "active"  # active, completed, paused
    started_at: str = None
    completed_at: str = None


class ABTestManager:
    """
    Manages A/B tests for prompt versions.

    Features:
    - Traffic splitting
    - Result collection
    - Statistical significance testing
    - Automatic winner detection
    - Performance comparison
    """

    def __init__(self, experiments_dir: str = None, results_dir: str = None):
        """
        Initialize A/B test manager.

        Args:
            experiments_dir: Directory for experiment configs
            results_dir: Directory for test results
        """
        if experiments_dir is None:
            base_dir = Path(__file__).parent
            experiments_dir = base_dir / "experiments"
            results_dir = base_dir / "results"

        self.experiments_dir = Path(experiments_dir)
        self.results_dir = Path(results_dir)

        # Create directories if they don't exist
        self.experiments_dir.mkdir(parents=True, exist_ok=True)
        self.results_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"ABTestManager initialized")

    def create_experiment(
        self,
        name: str,
        category: str,
        variant_a: str,
        variant_b: str,
        metric: str = "overall_score",
        traffic_split: float = 0.5,
        min_samples: int = 30
    ) -> ABTestConfig:
        """
        Create a new A/B test experiment.

        Args:
            name: Descriptive name for the experiment
            category: Prompt category (agent, rag, judge)
            variant_a: Version A (e.g., "1.0.0")
            variant_b: Version B (e.g., "2.0.0")
            metric: Primary metric to compare
            traffic_split: Proportion of traffic for A (0.0-1.0)
            min_samples: Minimum samples before determining winner

        Returns:
            ABTestConfig object

        Example:
            >>> manager = ABTestManager()
            >>> exp = manager.create_experiment(
            ...     name="Agent Prompt v2 Test",
            ...     category="agent",
            ...     variant_a="1.0.0",
            ...     variant_b="2.0.0",
            ...     metric="citation_accuracy"
            ... )
        """
        test_id = f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        config = ABTestConfig(
            test_id=test_id,
            name=name,
            category=category,
            variant_a=variant_a,
            variant_b=variant_b,
            metric=metric,
            traffic_split=traffic_split,
            min_samples=min_samples,
            status="active",
            started_at=datetime.now().isoformat()
        )

        # Save config
        config_path = self.experiments_dir / f"{test_id}.yaml"
        with open(config_path, 'w') as f:
            yaml.dump(asdict(config), f, default_flow_style=False)

        logger.info(f"Created A/B test: {test_id} - {name}")

        return config

    def select_variant(self, test_id: str) -> str:
        """
        Select variant (A or B) based on traffic split.

        Args:
            test_id: Test identifier

        Returns:
            "A" or "B"
        """
        config = self.load_experiment(test_id)

        if random.random() < config.traffic_split:
            return "A"
        else:
            return "B"

    def get_prompt_version(self, test_id: str, variant: str) -> str:
        """
        Get the prompt version for a variant.

        Args:
            test_id: Test identifier
            variant: "A" or "B"

        Returns:
            Version string (e.g., "1.0.0")
        """
        config = self.load_experiment(test_id)
        return config.variant_a if variant == "A" else config.variant_b

    def record_result(
        self,
        test_id: str,
        variant: str,
        metric_value: float,
        latency_ms: float,
        additional_metrics: Dict[str, Any] = None
    ) -> None:
        """
        Record a single test result.

        Args:
            test_id: Test identifier
            variant: "A" or "B"
            metric_value: Value of primary metric
            latency_ms: Latency in milliseconds
            additional_metrics: Other metrics to track
        """
        config = self.load_experiment(test_id)

        result = ABTestResult(
            variant=variant,
            prompt_version=self.get_prompt_version(test_id, variant),
            metric_value=metric_value,
            latency_ms=latency_ms,
            timestamp=datetime.now().isoformat(),
            test_id=test_id,
            additional_metrics=additional_metrics or {}
        )

        # Append to results file
        results_file = self.results_dir / f"{test_id}_results.yaml"

        if results_file.exists():
            with open(results_file, 'r') as f:
                results = yaml.safe_load(f) or []
        else:
            results = []

        results.append(asdict(result))

        with open(results_file, 'w') as f:
            yaml.dump(results, f, default_flow_style=False)

        logger.debug(f"Recorded result for {test_id} variant {variant}: {metric_value}")

    def load_experiment(self, test_id: str) -> ABTestConfig:
        """Load experiment configuration"""
        config_path = self.experiments_dir / f"{test_id}.yaml"

        if not config_path.exists():
            raise ValueError(f"Experiment not found: {test_id}")

        with open(config_path, 'r') as f:
            data = yaml.safe_load(f)

        return ABTestConfig(**data)

    def get_results(self, test_id: str) -> List[ABTestResult]:
        """Get all results for a test"""
        results_file = self.results_dir / f"{test_id}_results.yaml"

        if not results_file.exists():
            return []

        with open(results_file, 'r') as f:
            data = yaml.safe_load(f) or []

        return [ABTestResult(**r) for r in data]

    def analyze_results(self, test_id: str) -> Dict[str, Any]:
        """
        Analyze A/B test results with statistical testing.

        Returns:
            Dict with analysis including winner, p-value, etc.
        """
        config = self.load_experiment(test_id)
        results = self.get_results(test_id)

        if not results:
            return {"status": "no_data", "message": "No results recorded yet"}

        # Separate by variant
        a_metrics = [r.metric_value for r in results if r.variant == "A"]
        b_metrics = [r.metric_value for r in results if r.variant == "B"]

        # Check if we have enough samples
        if len(a_metrics) < config.min_samples or len(b_metrics) < config.min_samples:
            return {
                "status": "insufficient_data",
                "samples_a": len(a_metrics),
                "samples_b": len(b_metrics),
                "required": config.min_samples
            }

        # Calculate statistics
        import numpy as np

        analysis = {
            "test_id": test_id,
            "test_name": config.name,
            "variant_a": {
                "version": config.variant_a,
                "samples": len(a_metrics),
                "mean": float(np.mean(a_metrics)),
                "std": float(np.std(a_metrics)),
                "median": float(np.median(a_metrics))
            },
            "variant_b": {
                "version": config.variant_b,
                "samples": len(b_metrics),
                "mean": float(np.mean(b_metrics)),
                "std": float(np.std(b_metrics)),
                "median": float(np.median(b_metrics))
            }
        }

        # T-test for statistical significance
        t_stat, p_value = stats.ttest_ind(a_metrics, b_metrics)

        analysis["statistical_test"] = {
            "test": "independent_t_test",
            "t_statistic": float(t_stat),
            "p_value": float(p_value),
            "significant": p_value < (1 - config.confidence_level),
            "confidence_level": config.confidence_level
        }

        # Determine winner
        mean_a = analysis["variant_a"]["mean"]
        mean_b = analysis["variant_b"]["mean"]

        if analysis["statistical_test"]["significant"]:
            winner = "A" if mean_a > mean_b else "B"
            improvement = abs(mean_b - mean_a) / mean_a * 100
        else:
            winner = "inconclusive"
            improvement = 0

        analysis["conclusion"] = {
            "winner": winner,
            "improvement_percent": round(improvement, 2),
            "recommendation": self._get_recommendation(winner, improvement, p_value)
        }

        return analysis

    def _get_recommendation(self, winner: str, improvement: float, p_value: float) -> str:
        """Generate recommendation based on analysis"""
        if winner == "inconclusive":
            return f"No statistically significant difference (p={p_value:.4f}). Continue testing or keep current version."

        variant = "A" if winner == "A" else "B"
        return f"Variant {variant} is the winner with {improvement:.1f}% improvement (p={p_value:.4f}). Recommend deploying this version."

    def complete_experiment(self, test_id: str) -> Dict[str, Any]:
        """
        Complete an experiment and mark the winner.

        Returns:
            Analysis results
        """
        analysis = self.analyze_results(test_id)

        if analysis.get("status") == "insufficient_data":
            return analysis

        # Update config
        config = self.load_experiment(test_id)
        config.status = "completed"
        config.completed_at = datetime.now().isoformat()

        config_path = self.experiments_dir / f"{test_id}.yaml"
        with open(config_path, 'w') as f:
            yaml.dump(asdict(config), f, default_flow_style=False)

        logger.info(f"Completed experiment {test_id}. Winner: {analysis['conclusion']['winner']}")

        return analysis

    def list_active_experiments(self) -> List[ABTestConfig]:
        """List all active experiments"""
        experiments = []

        for config_file in self.experiments_dir.glob("*.yaml"):
            with open(config_file, 'r') as f:
                data = yaml.safe_load(f)
                config = ABTestConfig(**data)
                if config.status == "active":
                    experiments.append(config)

        return experiments


# Singleton instance
_ab_test_manager = None

def get_ab_test_manager() -> ABTestManager:
    """Get or create singleton ABTestManager instance"""
    global _ab_test_manager
    if _ab_test_manager is None:
        _ab_test_manager = ABTestManager()
    return _ab_test_manager
