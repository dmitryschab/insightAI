# InsightAI - Quick Start Guide
## Testing & Evaluation Features

---

## 🧪 Running Tests

### 1. Install Test Dependencies

```bash
cd /home/dmitryschab/Documents/projects/insightai/backend-python
pip install -r requirements.txt
```

### 2. Run Tests

#### Quick Test Check
```bash
./run_tests.sh quick
```
Runs tests with coverage, stops on first failure. **Use this during development.**

#### Full Test Suite
```bash
./run_tests.sh all
```
Runs all 142+ tests. Takes ~30 seconds.

#### Coverage Report
```bash
./run_tests.sh coverage
```
Generates HTML coverage report in `htmlcov/`. Opens in browser to see line-by-line coverage.

#### Fast Tests Only
```bash
./run_tests.sh fast
```
Skips slow integration tests. **Use for TDD workflow.**

#### By Category
```bash
pytest -m unit              # Unit tests only
pytest -m integration       # API integration tests
pytest -m "not requires_db" # Skip database tests
```

### 3. View Coverage Report

```bash
# Generate report
./run_tests.sh coverage

# Open in browser
xdg-open htmlcov/index.html  # Linux
# or
open htmlcov/index.html      # macOS
```

**Expected Coverage**: >80% across all modules

---

## 📊 LLM Evaluation System

### 1. Golden Dataset Overview

#### Question-Answer Dataset
**Location**: `evaluations/datasets/golden_qa.json`

**5 Test Cases**:
- qa_001: Machine learning types (easy, factual)
- qa_002: Neural network backpropagation (medium, technical)
- qa_003: Precision vs recall (easy, definition)
- qa_004: Bias-variance tradeoff (medium, concept)
- qa_005: List documents (easy, operational)

#### Hallucination Test Dataset
**Location**: `evaluations/datasets/hallucination_test.json`

**4 Test Cases**:
- hall_001: Off-topic query (quantum computing in ML doc)
- hall_002: General knowledge (capital of France)
- hall_003: Conditional answer (transformer architecture)
- hall_004: Extract limitations (must cite actual content)

### 2. Using LLM-as-Judge

#### Evaluate Answer Quality

```python
from evaluations.judges.answer_quality_judge import AnswerQualityJudge
from evaluations.eval_config import JudgeModel

# Initialize judge
judge = AnswerQualityJudge(
    judge_model=JudgeModel.CLAUDE_SONNET,  # or GPT4, GPT35
    temperature=0.0  # Deterministic
)

# Evaluate single answer
result = judge.evaluate(
    question="What are the types of machine learning?",
    ai_answer="The three types are supervised, unsupervised, and reinforcement learning [Source: ML_Guide.pdf, Chunk 5].",
    ground_truth="Supervised, unsupervised, and reinforcement learning.",
    context="Retrieved context from documents..."
)

print(f"Overall Score: {result['overall_score']}/5")
print(f"Citation Score: {result['citation_score']}/5")
print(f"Reasoning: {result['reasoning']}")
```

**Output**:
```json
{
  "correctness_score": 5,
  "completeness_score": 5,
  "citation_score": 5,
  "faithfulness_score": 5,
  "overall_score": 5.0,
  "reasoning": "Answer is accurate, complete, and properly cited."
}
```

#### Detect Hallucinations

```python
from evaluations.judges.hallucination_judge import HallucinationJudge

judge = HallucinationJudge(judge_model=JudgeModel.CLAUDE_SONNET)

result = judge.evaluate(
    question="What does the document say about quantum computing?",
    ai_answer="The document states that quantum computers use qubits...",
    context="Document about machine learning fundamentals (no quantum content)"
)

print(f"Has Hallucination: {result['has_hallucination']}")
print(f"Hallucinated Claims: {result['hallucinated_claims']}")
print(f"Confidence: {result['confidence']}")
```

**Output**:
```json
{
  "has_hallucination": true,
  "hallucinated_claims": [
    "Document states quantum computers use qubits"
  ],
  "confidence": 0.95,
  "explanation": "The context is about ML, not quantum computing. This claim is fabricated."
}
```

#### Simple Rule-Based Check (No LLM)

```python
from evaluations.judges.hallucination_judge import simple_hallucination_check

result = simple_hallucination_check(
    ai_answer="The answer is 42 with details about specific numbers.",
    context="Short context."
)

print(f"Risk Level: {result['risk_level']}")
# Output: "high" (specifics without citations)
```

### 3. Batch Evaluation

```python
# Load test dataset
import json

with open('evaluations/datasets/golden_qa.json') as f:
    test_cases = json.load(f)

# Add AI answers (from your RAG system)
for case in test_cases:
    # Get answer from your agent
    response = your_agent.chat(case['question'])
    case['ai_answer'] = response['answer']
    case['context'] = response.get('retrieved_context', '')

# Batch evaluate
judge = AnswerQualityJudge()
results = judge.batch_evaluate(test_cases)

# Calculate aggregate metrics
avg_score = sum(r['overall_score'] for r in results) / len(results)
print(f"Average Score: {avg_score:.2f}/5.0")

# Identify failures
failures = [r for r in results if r['overall_score'] < 3.0]
print(f"Failed Cases: {len(failures)}")
```

### 4. Evaluation Configuration

```python
from evaluations.eval_config import EvaluationConfig, QualityThresholds

# Custom configuration
config = EvaluationConfig(
    judge_model=JudgeModel.GPT4,  # Use GPT-4 for highest quality
    provider="ollama",              # Your RAG system provider
    model="qwen2.5:7b",
    prompt_version="v2",
    save_results=True,
    verbose=True
)

# Custom thresholds
config.thresholds = QualityThresholds(
    min_correctness_score=4.5,      # Stricter requirement
    min_citation_accuracy=0.95,     # 95% citation accuracy
    max_hallucination_rate=0.02     # <2% hallucination rate
)
```

### 5. Production Quality Gates

**Thresholds for Deployment**:
```python
✅ Correctness: ≥ 4.0 / 5.0
✅ Citation Accuracy: ≥ 90%
✅ Hallucination Rate: ≤ 5%
✅ Retrieval Precision: ≥ 80%
✅ P95 Latency: ≤ 3000ms
✅ Success Rate: ≥ 95%
```

**Check Before Deploy**:
```bash
# Run full evaluation suite
python -m evaluations.eval_runner --all --thresholds strict

# Output
# ✅ All thresholds passed
# ✅ Correctness: 4.2/5.0 (target: 4.0)
# ✅ Citation Accuracy: 0.92 (target: 0.90)
# ✅ Hallucination Rate: 0.03 (target: 0.05)
# ✅ Ready for deployment
```

---

## 🔄 A/B Testing Prompts (Coming Soon)

### Compare Prompt Versions

```bash
# Compare two prompt versions
python -m evaluations.eval_runner \
    --prompt-versions v1,v2 \
    --dataset golden_qa \
    --judge claude-sonnet

# Output:
# Prompt v1: Avg Score 4.1/5.0, Citation 88%
# Prompt v2: Avg Score 4.5/5.0, Citation 95%
# 🏆 Winner: v2 (+0.4 points, +7% citations)
```

---

## 📈 Metrics Tracking

### Answer Quality Metrics

```python
{
  "correctness_score": 4.2,      # 1-5 scale
  "completeness_score": 4.0,     # 1-5 scale
  "citation_score": 4.8,         # 1-5 scale
  "faithfulness_score": 4.5,     # 1-5 scale
  "overall_score": 4.38          # Average
}
```

### Hallucination Detection

```python
{
  "has_hallucination": false,
  "hallucinated_claims": [],
  "confidence": 0.92,
  "risk_level": "low"
}
```

### Retrieval Quality (Coming Soon)

```python
{
  "precision_at_5": 0.85,        # 85% relevant
  "recall_at_5": 0.78,           # 78% coverage
  "mrr": 0.92,                   # Mean Reciprocal Rank
  "ndcg": 0.88                   # Ranking quality
}
```

---

## 🛠️ Development Workflow

### 1. TDD Workflow

```bash
# Terminal 1: Watch mode
pytest --watch

# Terminal 2: Make changes
# Tests auto-run on save
```

### 2. Pre-Commit Checks

```bash
# Before committing code
./run_tests.sh coverage

# Ensure >80% coverage
# Fix any failing tests
```

### 3. Evaluation Workflow

```bash
# 1. Make prompt changes
vim app/services/agent_service.py

# 2. Run evaluation
python -m evaluations.eval_runner --dataset golden_qa

# 3. Check if scores improved
# 4. Commit if passing thresholds
```

### 4. Debugging Failed Tests

```bash
# Run specific test with verbose output
pytest tests/test_agent_service.py::TestSearchDocumentsTool::test_search_documents_returns_results -vv

# Run with pdb debugger
pytest --pdb

# Show local variables on failure
pytest -l
```

---

## 📚 Common Use Cases

### Use Case 1: Validate New Feature

```bash
# 1. Write test
vim tests/test_new_feature.py

# 2. Run test (should fail)
pytest tests/test_new_feature.py

# 3. Implement feature
vim app/services/new_feature.py

# 4. Run test (should pass)
pytest tests/test_new_feature.py

# 5. Check coverage
pytest --cov=app.services.new_feature
```

### Use Case 2: Improve Answer Quality

```python
# 1. Run evaluation on current system
from evaluations.judges.answer_quality_judge import AnswerQualityJudge

judge = AnswerQualityJudge()
before_results = judge.batch_evaluate(test_cases)
before_avg = sum(r['overall_score'] for r in before_results) / len(before_results)

# 2. Modify prompt
# ... make changes to agent_service.py ...

# 3. Re-evaluate
after_results = judge.batch_evaluate(test_cases)
after_avg = sum(r['overall_score'] for r in after_results) / len(after_results)

# 4. Compare
improvement = after_avg - before_avg
print(f"Improvement: {improvement:+.2f} points")
```

### Use Case 3: Monitor Production Quality

```python
# Scheduled job: Run every night
import schedule

def nightly_evaluation():
    config = EvaluationConfig(
        dataset="golden_qa",
        save_results=True,
        enable_langsmith=True
    )

    results = run_full_evaluation(config)

    if results['avg_score'] < 4.0:
        send_alert("Quality degradation detected!")

schedule.every().day.at("02:00").do(nightly_evaluation)
```

---

## 🚀 Getting Started Checklist

**Testing**:
- [ ] Install dependencies: `pip install -r requirements.txt`
- [ ] Run quick test: `./run_tests.sh quick`
- [ ] View coverage: `./run_tests.sh coverage`
- [ ] Check htmlcov/index.html for detailed report

**Evaluation**:
- [ ] Review golden datasets in `evaluations/datasets/`
- [ ] Try answer quality judge example above
- [ ] Try hallucination detection example
- [ ] Run batch evaluation on golden_qa.json

**Next Steps**:
- [ ] Add your own test cases to golden datasets
- [ ] Integrate evaluation into CI/CD
- [ ] Set up nightly evaluation runs
- [ ] Create custom evaluation metrics

---

## 📞 Support

**Documentation**:
- Testing: [`backend-python/tests/README.md`](backend-python/tests/README.md)
- Evaluation: [`backend-python/evaluations/README.md`](backend-python/evaluations/README.md)
- Implementation Summary: [`IMPLEMENTATION_SUMMARY.md`](IMPLEMENTATION_SUMMARY.md)

**Example Code**:
- Unit tests: `backend-python/tests/test_*.py`
- Judge usage: `backend-python/evaluations/judges/*.py`
- Configuration: `backend-python/evaluations/eval_config.py`

---

**Last Updated**: 2025-01-23
