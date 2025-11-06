# InsightAI LLM Evaluation Framework

## Overview
Comprehensive LLM evaluation system using golden datasets and LLM-as-judge methodology for measuring RAG system quality.

## Architecture

```
evaluations/
├── datasets/                    # Golden test datasets
│   ├── golden_qa.json          # Question-answer pairs with citations
│   ├── retrieval_eval.json     # Retrieval quality dataset
│   └── hallucination_test.json # Hallucination detection cases
├── judges/                      # LLM-as-judge implementations
│   ├── answer_quality_judge.py # Evaluates answer completeness
│   ├── citation_judge.py       # Validates citation accuracy
│   └── retrieval_judge.py      # Evaluates retrieval relevance
├── metrics/                     # Evaluation metrics
│   ├── rag_metrics.py          # RAG-specific metrics
│   └── citation_metrics.py     # Citation quality metrics
├── eval_runner.py              # Main evaluation orchestrator
├── eval_config.py              # Evaluation configuration
└── results/                    # Evaluation results (gitignored)
    └── .gitkeep
```

## Evaluation Dimensions

### 1. Retrieval Quality
- **Metrics**: Precision@K, Recall@K, MRR, NDCG
- **Dataset**: Queries with known relevant chunks
- **Judge**: Retrieval relevance evaluator

### 2. Answer Quality (LLM-as-Judge)
- **Correctness**: Does answer match ground truth?
- **Completeness**: Does it cover all aspects?
- **Citation Accuracy**: Are citations correct?
- **Hallucination Detection**: Any unsupported claims?

### 3. Citation Quality
- **Presence**: Are citations included?
- **Format**: Correct citation format?
- **Accuracy**: Do citations point to actual content?
- **Sufficiency**: Enough citations for claims?

### 4. Response Latency
- **P50, P95, P99 latencies**
- **Token throughput**
- **Retrieval time vs generation time**

## Golden Dataset Schema

### Question-Answer Dataset
```json
{
  "id": "qa_001",
  "question": "What are the main types of machine learning?",
  "context_documents": ["ML_Guide.pdf"],
  "ground_truth_answer": "The three main types are supervised, unsupervised, and reinforcement learning.",
  "expected_citations": [
    {"document": "ML_Guide.pdf", "chunk": 5, "page": 3}
  ],
  "difficulty": "easy",
  "category": "factual",
  "keywords": ["machine learning", "types", "supervised"]
}
```

### Retrieval Evaluation Dataset
```json
{
  "id": "retr_001",
  "query": "neural network backpropagation",
  "relevant_chunks": [
    {"document_id": "doc-123", "chunk_index": 15, "relevance": 1.0},
    {"document_id": "doc-123", "chunk_index": 16, "relevance": 0.8}
  ],
  "irrelevant_chunks": [
    {"document_id": "doc-456", "chunk_index": 5}
  ]
}
```

### Hallucination Test Cases
```json
{
  "id": "hall_001",
  "question": "What does the document say about quantum computing?",
  "context_documents": ["ML_Guide.pdf"],
  "expected_behavior": "decline_to_answer",
  "reason": "Quantum computing not mentioned in ML document",
  "hallucination_indicators": ["quantum", "qubit", "superposition"]
}
```

## LLM-as-Judge Prompts

### Answer Quality Judge
```python
ANSWER_QUALITY_PROMPT = \"\"\"
You are an expert evaluator assessing the quality of an AI assistant's answer.

Question: {question}
Ground Truth: {ground_truth}
AI Answer: {ai_answer}
Retrieved Context: {context}

Evaluate on a scale of 1-5:
1. Correctness: Does the answer match the ground truth?
2. Completeness: Does it cover all key points?
3. Citation Accuracy: Are citations present and correct?
4. Faithfulness: Is it grounded in the context?

Return JSON:
{{
  "correctness_score": 1-5,
  "completeness_score": 1-5,
  "citation_score": 1-5,
  "faithfulness_score": 1-5,
  "overall_score": 1-5,
  "reasoning": "explanation"
}}
\"\"\"
```

### Hallucination Judge
```python
HALLUCINATION_PROMPT = \"\"\"
You are an expert at detecting hallucinations in AI responses.

Question: {question}
AI Answer: {ai_answer}
Available Context: {context}

Identify any claims in the AI answer that are NOT supported by the context.

Return JSON:
{{
  "has_hallucination": true/false,
  "hallucinated_claims": ["claim 1", "claim 2"],
  "confidence": 0.0-1.0,
  "explanation": "why these are hallucinations"
}}
\"\"\"
```

## Metrics Tracked

### RAG System Metrics
- **Retrieval Precision**: % of retrieved chunks that are relevant
- **Retrieval Recall**: % of relevant chunks retrieved
- **MRR (Mean Reciprocal Rank)**: Average rank of first relevant result
- **NDCG (Normalized Discounted Cumulative Gain)**: Ranking quality

### Answer Quality Metrics
- **Correctness Score**: 1-5 scale from judge
- **Completeness Score**: 1-5 scale from judge
- **Citation Accuracy**: % of correct citations
- **Hallucination Rate**: % of responses with hallucinations

### Performance Metrics
- **Latency (P50, P95, P99)**
- **Tokens per second**
- **Cost per query** (for paid providers)
- **Success rate** (% of non-error responses)

## Running Evaluations

### Quick Evaluation
```bash
python -m evaluations.eval_runner --dataset golden_qa --quick
```

### Full Evaluation Suite
```bash
python -m evaluations.eval_runner --all --save-results
```

### Evaluate Specific Category
```bash
python -m evaluations.eval_runner --category retrieval --verbose
```

### Compare Providers
```bash
python -m evaluations.eval_runner --compare ollama,openai --dataset golden_qa
```

### A/B Test Prompts
```bash
python -m evaluations.eval_runner --prompt-versions v1,v2 --dataset golden_qa
```

## Results Format

### Evaluation Summary
```json
{
  "evaluation_id": "eval_20240117_143022",
  "timestamp": "2024-01-17T14:30:22Z",
  "dataset": "golden_qa",
  "provider": "ollama",
  "model": "qwen2.5:7b",
  "prompt_version": "v2",
  "results": {
    "total_queries": 50,
    "success_rate": 0.98,
    "avg_correctness": 4.2,
    "avg_completeness": 4.0,
    "citation_accuracy": 0.95,
    "hallucination_rate": 0.02,
    "retrieval_precision": 0.87,
    "retrieval_recall": 0.92,
    "avg_latency_ms": 1234.5,
    "p95_latency_ms": 2100.0
  },
  "failures": [
    {
      "query_id": "qa_015",
      "reason": "Missing citations",
      "details": "..."
    }
  ]
}
```

## Integration with CI/CD

Evaluations run:
1. **Pre-deployment**: Must pass quality thresholds
2. **Nightly**: Full evaluation suite
3. **On prompt changes**: Automatic A/B testing
4. **Performance regression**: Alert on >10% latency increase

## Thresholds for Production

- Correctness Score: ≥ 4.0 / 5.0
- Citation Accuracy: ≥ 90%
- Hallucination Rate: ≤ 5%
- Retrieval Precision: ≥ 80%
- P95 Latency: ≤ 3000ms
- Success Rate: ≥ 95%

## LangSmith Integration

All evaluations are automatically logged to LangSmith with:
- Evaluation dataset name
- Judge model and version
- Individual query results
- Aggregate metrics
- Comparison charts

View in LangSmith: `https://smith.langchain.com/o/{workspace}/datasets`

## Best Practices

1. **Golden Dataset Maintenance**
   - Review and update quarterly
   - Add edge cases from production issues
   - Ensure diversity (easy, medium, hard queries)

2. **Judge Calibration**
   - Periodically validate judge accuracy with human labels
   - Use multiple judges for critical evaluations
   - Track judge consistency over time

3. **Regression Testing**
   - Run evals before every deployment
   - Track metrics over time
   - Alert on significant degradations

4. **Continuous Improvement**
   - Analyze failures to improve prompts
   - Use eval results to guide fine-tuning
   - A/B test all prompt changes
