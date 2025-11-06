# LLM Evaluation - Quick Reference Card 🚀

## One-Line Test
```bash
cd ~/Documents/projects/insightai/backend-python && python test_evaluation.py
```

---

## Common Use Cases

### 1. Evaluate a Single Answer
```python
from evaluations.judges.answer_quality_judge import AnswerQualityJudge
from evaluations.eval_config import JudgeModel

judge = AnswerQualityJudge(judge_model=JudgeModel.CLAUDE_SONNET, temperature=0.0)

result = judge.evaluate(
    question="What are the main types of ML?",
    ai_answer="The three types are supervised, unsupervised, and reinforcement. [Source: ML.pdf, Chunk 5]",
    ground_truth="The three main types are supervised, unsupervised, and reinforcement learning.",
    context="Retrieved: supervised, unsupervised, reinforcement learning..."
)

print(f"Score: {result['overall_score']}/5")
print(f"Pass: {result['overall_score'] >= 4.0}")
```

### 2. Check for Hallucinations (Fast)
```python
from evaluations.judges.hallucination_judge import simple_hallucination_check

result = simple_hallucination_check(
    ai_answer="The model achieved 95% accuracy in 2024...",
    context="Retrieved context..."
)

if result['risk_level'] == 'high':
    print("⚠️ High hallucination risk!")
```

### 3. Check for Hallucinations (LLM Judge)
```python
from evaluations.judges.hallucination_judge import HallucinationJudge

judge = HallucinationJudge()
result = judge.evaluate(
    question="What does doc say about X?",
    ai_answer="The doc says...",
    context="Retrieved context..."
)

if result['has_hallucination']:
    print(f"Claims: {result['hallucinated_claims']}")
```

### 4. Batch Evaluate Test Suite
```python
import json
from evaluations.judges.answer_quality_judge import AnswerQualityJudge

# Load golden dataset
with open('evaluations/datasets/golden_qa.json') as f:
    golden_data = json.load(f)

# Prepare test cases (run your RAG system first)
test_cases = []
for item in golden_data:
    ai_answer, context = run_your_rag_system(item['question'])
    test_cases.append({
        'id': item['id'],
        'question': item['question'],
        'ai_answer': ai_answer,
        'ground_truth_answer': item['ground_truth_answer'],
        'context': context
    })

# Batch evaluate
judge = AnswerQualityJudge()
results = judge.batch_evaluate(test_cases)

# Metrics
avg_score = sum(r['overall_score'] for r in results) / len(results)
pass_rate = sum(1 for r in results if r['overall_score'] >= 4.0) / len(results)

print(f"Average: {avg_score:.2f}/5.0")
print(f"Pass Rate: {pass_rate*100:.1f}%")
```

---

## Judge Models

```python
from evaluations.eval_config import JudgeModel

# Highest accuracy (recommended)
JudgeModel.CLAUDE_SONNET  # claude-3-5-sonnet-20241022
JudgeModel.GPT4           # gpt-4-turbo-preview

# Faster/cheaper
JudgeModel.CLAUDE_OPUS    # claude-3-opus-20240229
JudgeModel.GPT35          # gpt-3.5-turbo

# Local (free)
JudgeModel.OLLAMA_QWEN    # qwen2.5:7b
```

---

## Production Thresholds

```python
from evaluations.eval_config import QualityThresholds

thresholds = QualityThresholds()
# min_correctness_score: 4.0 / 5.0
# min_citation_accuracy: 0.90 (90%)
# max_hallucination_rate: 0.05 (5%)
# min_retrieval_precision: 0.80 (80%)
# max_p95_latency_ms: 3000
# min_success_rate: 0.95 (95%)
```

---

## Evaluation Result Format

### Answer Quality
```python
{
    'correctness_score': 5,      # 1-5 (factual accuracy)
    'completeness_score': 4,     # 1-5 (coverage)
    'citation_score': 5,         # 1-5 (citation format)
    'faithfulness_score': 5,     # 1-5 (no hallucinations)
    'overall_score': 4.75,       # Average
    'reasoning': 'The answer...' # Explanation
}
```

### Hallucination Detection
```python
{
    'has_hallucination': True,
    'hallucinated_claims': ['claim 1', 'claim 2'],
    'confidence': 0.9,           # 0.0-1.0
    'explanation': 'These claims are not...'
}
```

### Fast Hallucination Check
```python
{
    'risk_level': 'high',        # high/medium/low
    'has_citations': False,
    'declined_to_answer': False,
    'has_specifics_without_citation': True,
    'suspiciously_detailed': True
}
```

---

## File Locations

```
insightai/
├── EVALUATION_USAGE_GUIDE.md          ← Full documentation
├── EVALUATION_QUICK_REFERENCE.md      ← This file
├── TEST_RESULTS.md                    ← Test output
└── backend-python/
    ├── test_evaluation.py             ← Demo script
    └── evaluations/
        ├── README.md                  ← Architecture
        ├── eval_config.py             ← Config
        ├── judges/
        │   ├── answer_quality_judge.py
        │   └── hallucination_judge.py
        └── datasets/
            ├── golden_qa.json         ← 5 test cases
            └── hallucination_test.json ← 4 test cases
```

---

## Common Commands

```bash
# Run full demo
cd backend-python && python test_evaluation.py

# Load golden dataset
python -c "import json; print(json.load(open('evaluations/datasets/golden_qa.json')))"

# Check if API keys set
echo $ANTHROPIC_API_KEY | cut -c1-10

# Install dependencies
pip install anthropic openai python-dotenv

# Quick Python test
python -c "from evaluations.judges.answer_quality_judge import AnswerQualityJudge; print('✓ Ready')"
```

---

## Debugging

### "API key not found"
```bash
# Check .env file
cat .env | grep ANTHROPIC

# Or set directly
export ANTHROPIC_API_KEY='sk-ant-...'
```

### "Module not found"
```bash
cd backend-python
pip install -r requirements.txt
```

### "Judge returns errors"
- Verify API key is valid
- Check API credits balance
- Try with temperature=0.0
- Check response JSON parsing

---

## Integration with RAG System

```python
# Example: Wrap your RAG function
from evaluations.judges.answer_quality_judge import AnswerQualityJudge
from evaluations.judges.hallucination_judge import simple_hallucination_check

judge = AnswerQualityJudge()

def query_with_evaluation(question, ground_truth=None):
    # Your RAG system
    answer, context = your_rag_function(question)

    # Fast check
    quick = simple_hallucination_check(answer, context)
    if quick['risk_level'] == 'high':
        print("⚠️ High risk detected!")

    # Full eval (if ground truth available)
    if ground_truth:
        result = judge.evaluate(question, answer, ground_truth, context)
        if result['overall_score'] < 4.0:
            print(f"⚠️ Low quality: {result['overall_score']}/5")

    return answer
```

---

## Interview Sound Bites 🎯

**"How do you evaluate LLM outputs?"**
> "I use LLM-as-judge methodology with Claude Sonnet evaluating on 4 dimensions: correctness, completeness, citation accuracy, and faithfulness. I also have fast rule-based checks for real-time monitoring."

**"How do you detect hallucinations?"**
> "Two approaches: 1) Fast rule-based checks for specifics without citations, running in <1ms, and 2) LLM-judge that compares answer claims against retrieved context to identify unsupported statements."

**"What are your quality thresholds?"**
> "Production thresholds: correctness ≥4.0/5.0, citation accuracy ≥90%, hallucination rate ≤5%. These are enforced in CI/CD before deployment."

**"How do you handle golden datasets?"**
> "I maintain golden test sets with ground truth answers and expected citations, covering different difficulty levels and query types. We evaluate against these before each release."

**"What metrics do you track?"**
> "Answer quality scores (correctness, completeness, citations, faithfulness), hallucination detection rate, retrieval precision/recall, latency percentiles, and pass rate against thresholds."

---

## Quick Performance Reference

| Operation | Time | Cost | When to Use |
|-----------|------|------|-------------|
| Fast hallucination check | <1ms | Free | Real-time monitoring |
| Answer quality eval | ~3s | $0.01 | Development/testing |
| Hallucination judge | ~3.5s | $0.01 | Critical checks |
| Batch eval (10 items) | ~30s | $0.10 | Pre-deployment |

---

## Next Actions

1. ✅ Run: `python test_evaluation.py`
2. ✅ Read: `EVALUATION_USAGE_GUIDE.md`
3. ✅ Review: `TEST_RESULTS.md`
4. 📝 Add your own test cases to `golden_qa.json`
5. 🔄 Integrate into your RAG pipeline
6. 📊 Track metrics over time

---

*Keep this handy for interviews and development! 🚀*
