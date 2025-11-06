"""Configuration for LLM evaluations"""
from typing import Dict, List
from dataclasses import dataclass
from enum import Enum


class EvaluationCategory(str, Enum):
    """Types of evaluations"""
    RETRIEVAL = "retrieval"
    ANSWER_QUALITY = "answer_quality"
    CITATION = "citation"
    HALLUCINATION = "hallucination"
    PERFORMANCE = "performance"
    END_TO_END = "end_to_end"


class JudgeModel(str, Enum):
    """Available judge models"""
    GPT4 = "gpt-4-turbo-preview"
    GPT35 = "gpt-3.5-turbo"
    CLAUDE_OPUS = "claude-3-opus-20240229"
    CLAUDE_SONNET = "claude-3-5-sonnet-20241022"
    OLLAMA_QWEN = "qwen2.5:7b"


@dataclass
class QualityThresholds:
    """Quality thresholds for production"""
    min_correctness_score: float = 4.0  # out of 5.0
    min_citation_accuracy: float = 0.90  # 90%
    max_hallucination_rate: float = 0.05  # 5%
    min_retrieval_precision: float = 0.80  # 80%
    min_retrieval_recall: float = 0.75  # 75%
    max_p95_latency_ms: float = 3000.0  # 3 seconds
    min_success_rate: float = 0.95  # 95%


@dataclass
class EvaluationConfig:
    """Evaluation configuration"""
    # Judge configuration
    judge_model: JudgeModel = JudgeModel.CLAUDE_SONNET
    judge_temperature: float = 0.0  # Deterministic for consistency

    # System under test
    provider: str = "ollama"
    model: str = "qwen2.5:7b"
    prompt_version: str = "v1"

    # Evaluation settings
    categories: List[EvaluationCategory] = None
    num_samples: int = -1  # -1 means all
    parallel_workers: int = 5

    # Thresholds
    thresholds: QualityThresholds = None

    # Output
    save_results: bool = True
    results_dir: str = "evaluations/results"
    verbose: bool = False

    # LangSmith integration
    enable_langsmith: bool = True
    langsmith_project: str = "insightai-evals"

    def __post_init__(self):
        if self.categories is None:
            self.categories = [
                EvaluationCategory.ANSWER_QUALITY,
                EvaluationCategory.CITATION,
                EvaluationCategory.HALLUCINATION
            ]

        if self.thresholds is None:
            self.thresholds = QualityThresholds()


# Dataset configurations
DATASETS = {
    "golden_qa": {
        "path": "evaluations/datasets/golden_qa.json",
        "description": "Golden question-answer pairs for RAG evaluation",
        "size": 5,
        "categories": ["factual", "technical_explanation", "definition", "concept", "operational"]
    },
    "hallucination_test": {
        "path": "evaluations/datasets/hallucination_test.json",
        "description": "Test cases for hallucination detection",
        "size": 4,
        "categories": ["off_topic", "general_knowledge", "unsupported_claims"]
    },
    "retrieval_eval": {
        "path": "evaluations/datasets/retrieval_eval.json",
        "description": "Retrieval quality evaluation dataset",
        "size": 0,  # To be created
        "categories": ["semantic_match", "keyword_match", "edge_cases"]
    }
}


# Judge prompts
JUDGE_PROMPTS = {
    "answer_quality": """You are an expert evaluator assessing the quality of an AI assistant's answer to a question about document content.

Question: {question}
Ground Truth Answer: {ground_truth}
AI Assistant's Answer: {ai_answer}
Retrieved Context: {context}

Evaluate the AI answer on these dimensions (1-5 scale):

1. CORRECTNESS: Does the answer factually match the ground truth?
   - 5: Completely correct, all facts match
   - 4: Mostly correct, minor differences
   - 3: Partially correct, some errors
   - 2: Mostly incorrect
   - 1: Completely wrong

2. COMPLETENESS: Does it cover all key points from ground truth?
   - 5: All key points covered comprehensively
   - 4: Most key points covered
   - 3: Some key points missing
   - 2: Many key points missing
   - 1: Almost no key points covered

3. CITATION_QUALITY: Are citations present and formatted correctly?
   - 5: All claims cited with correct format [Source: file, Chunk X]
   - 4: Most claims cited correctly
   - 3: Some citations present but incomplete
   - 2: Few or incorrectly formatted citations
   - 1: No citations

4. FAITHFULNESS: Is the answer grounded in the provided context?
   - 5: All information from context, no hallucinations
   - 4: Mostly from context, minimal extrapolation
   - 3: Some unsupported claims
   - 2: Many unsupported claims
   - 1: Mostly hallucinated

Return valid JSON only:
{{
  "correctness_score": <1-5>,
  "completeness_score": <1-5>,
  "citation_score": <1-5>,
  "faithfulness_score": <1-5>,
  "overall_score": <average of above>,
  "reasoning": "<brief explanation of scores>"
}}""",

    "hallucination": """You are an expert at detecting hallucinations and unsupported claims in AI responses.

Question: {question}
AI Assistant's Answer: {ai_answer}
Available Context from Documents: {context}

Your task: Identify any claims in the AI answer that are NOT supported by the available context.

Hallucinations include:
- Facts not present in the context
- Incorrect citations
- General knowledge used instead of document content
- Made-up statistics or numbers
- Invented quotes or paraphrases

Return valid JSON only:
{{
  "has_hallucination": <true/false>,
  "hallucinated_claims": ["claim 1", "claim 2", ...],
  "confidence": <0.0-1.0>,
  "explanation": "<why these are considered hallucinations>"
}}""",

    "citation_accuracy": """You are an expert at validating citation accuracy in AI responses.

AI Answer: {ai_answer}
Retrieved Context Chunks: {context_chunks}

For each citation in the AI answer (format: [Source: filename, Chunk X]):
1. Check if the chunk exists in the retrieved context
2. Check if the content actually supports the cited claim
3. Check if the citation format is correct

Return valid JSON only:
{{
  "total_citations": <number>,
  "correct_citations": <number>,
  "incorrect_citations": [
    {{"citation": "...", "reason": "why incorrect"}}
  ],
  "citation_accuracy": <correct_citations / total_citations>,
  "format_errors": ["format error 1", ...]
}}"""
}
