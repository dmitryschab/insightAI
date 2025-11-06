# LLM Evaluation System - Quick Usage Guide

## Overview
The InsightAI LLM Evaluation System uses **LLM-as-judge** methodology to evaluate your RAG system's quality. It includes:
- ✅ Answer Quality Judge (correctness, completeness, citations, faithfulness)
- ✅ Hallucination Detection Judge
- ✅ Golden Q&A datasets
- ✅ Rule-based fast checks (no API calls)

## Quick Start

### 1. Run the Demo Script
```bash
cd backend-python
python test_evaluation.py
```

This will run 4 examples:
1. **Answer Quality Evaluation** - Scores an answer on multiple dimensions
2. **Hallucination Detection** - Detects unsupported claims
3. **Simple Rule-Based Check** - Fast checks without LLM calls
4. **Batch Evaluation** - Shows how to process golden datasets

### 2. Use in Your Code

#### Example: Evaluate a Single Answer
```python
from evaluations.judges.answer_quality_judge import AnswerQualityJudge
from evaluations.eval_config import JudgeModel

# Initialize judge (Claude Sonnet recommended for accuracy)
judge = AnswerQualityJudge(
    judge_model=JudgeModel.CLAUDE_SONNET,
    temperature=0.0
)

# Evaluate an answer
result = judge.evaluate(
    question="What are the main types of machine learning?",
    ai_answer="The three types are supervised, unsupervised, and reinforcement learning. [Source: ML_Guide.pdf, Chunk 5]",
    ground_truth="The three main types are supervised, unsupervised, and reinforcement learning.",
    context="Retrieved text about ML types..."
)

# Check results
print(f"Overall Score: {result['overall_score']}/5")
print(f"Reasoning: {result['reasoning']}")

# Check if it passes production thresholds
if result['overall_score'] >= 4.0:
    print("✅ PASSED - Production quality")
else:
    print("❌ FAILED - Below threshold")
```

#### Example: Detect Hallucinations
```python
from evaluations.judges.hallucination_judge import HallucinationJudge

judge = HallucinationJudge(judge_model=JudgeModel.CLAUDE_SONNET)

result = judge.evaluate(
    question="What does the doc say about quantum computing?",
    ai_answer="It explains quantum computing uses qubits...",
    context="Machine learning fundamentals..."  # No quantum content!
)

if result['has_hallucination']:
    print(f"⚠️  HALLUCINATION DETECTED!")
    print(f"Claims: {result['hallucinated_claims']}")
    print(f"Confidence: {result['confidence']}")
```

#### Example: Fast Rule-Based Check (No API calls)
```python
from evaluations.judges.hallucination_judge import simple_hallucination_check

result = simple_hallucination_check(
    ai_answer="The model achieved 95% accuracy...",
    context="Retrieved context..."
)

print(f"Risk Level: {result['risk_level']}")  # high/medium/low
print(f"Has Citations: {result['has_citations']}")
```

### 3. Batch Evaluate Your RAG System

```python
import json
from evaluations.judges.answer_quality_judge import AnswerQualityJudge

# Load golden dataset
with open('evaluations/datasets/golden_qa.json') as f:
    golden_data = json.load(f)

# Initialize judge
judge = AnswerQualityJudge()

# Run your RAG system and collect results
test_cases = []
for item in golden_data:
    # Run your RAG system
    ai_answer, context = run_your_rag_system(item['question'])

    test_cases.append({
        'id': item['id'],
        'question': item['question'],
        'ai_answer': ai_answer,
        'ground_truth_answer': item['ground_truth_answer'],
        'context': context
    })

# Batch evaluate
results = judge.batch_evaluate(test_cases)

# Calculate aggregate metrics
avg_score = sum(r['overall_score'] for r in results) / len(results)
print(f"Average Quality Score: {avg_score:.2f}/5.0")

# Check pass rate
pass_rate = sum(1 for r in results if r['overall_score'] >= 4.0) / len(results)
print(f"Pass Rate: {pass_rate * 100:.1f}% (threshold: 80%)")
```

## Available Judge Models

You can use different LLM models as judges:

```python
from evaluations.eval_config import JudgeModel

# Best accuracy (requires API key)
judge = AnswerQualityJudge(judge_model=JudgeModel.CLAUDE_SONNET)
judge = AnswerQualityJudge(judge_model=JudgeModel.GPT4)

# Faster/cheaper
judge = AnswerQualityJudge(judge_model=JudgeModel.CLAUDE_OPUS)
judge = AnswerQualityJudge(judge_model=JudgeModel.GPT35)

# Local (free, requires Ollama installed)
judge = AnswerQualityJudge(judge_model=JudgeModel.OLLAMA_QWEN)
```

## Production Quality Thresholds

From `evaluations/eval_config.py`:
```python
✅ Correctness Score:  >= 4.0 / 5.0
✅ Citation Accuracy:  >= 90%
✅ Hallucination Rate: <= 5%
✅ Retrieval Precision: >= 80%
✅ P95 Latency:        <= 3000ms
✅ Success Rate:       >= 95%
```

## Evaluation Metrics Explained

### Answer Quality Judge Returns:
- **correctness_score** (1-5): Factual accuracy vs ground truth
- **completeness_score** (1-5): Coverage of key points
- **citation_score** (1-5): Citation presence and formatting
- **faithfulness_score** (1-5): Grounded in context (no hallucinations)
- **overall_score** (1-5): Average of above
- **reasoning**: Explanation of scores

### Hallucination Judge Returns:
- **has_hallucination** (bool): True if unsupported claims detected
- **hallucinated_claims** (list): Specific claims not in context
- **confidence** (0-1): Judge's confidence level
- **explanation**: Why claims are hallucinations

## File Structure
```
evaluations/
├── README.md                    # Detailed architecture docs
├── eval_config.py              # Configuration and thresholds
├── judges/
│   ├── answer_quality_judge.py # Answer quality evaluator
│   └── hallucination_judge.py  # Hallucination detector
├── datasets/
│   ├── golden_qa.json          # 5 test Q&A pairs
│   └── hallucination_test.json # 4 hallucination test cases
└── results/                    # Evaluation results (gitignored)
```

## Tips for Best Results

1. **Use Consistent Judge Model**
   - Claude Sonnet recommended for accuracy
   - Use same model across evaluations for fair comparison

2. **Calibrate Your Judges**
   - Manually review first 10-20 evaluations
   - Verify judge scores match your assessment
   - Adjust prompts if needed

3. **Build Your Golden Dataset**
   - Add real user queries that caused issues
   - Include edge cases (off-topic, ambiguous)
   - Cover different difficulty levels
   - Update quarterly

4. **Track Over Time**
   - Run evals before each deployment
   - Track metrics in spreadsheet/dashboard
   - Alert on >10% degradation

5. **A/B Test Prompts**
   - Evaluate both versions on same dataset
   - Compare average scores
   - Statistical significance matters (need 50+ samples)

## Integration with Your RAG System

To integrate evaluations into your RAG pipeline:

```python
from app.services.rag_service import query_documents  # Your RAG function
from evaluations.judges.answer_quality_judge import AnswerQualityJudge
from evaluations.judges.hallucination_judge import simple_hallucination_check

judge = AnswerQualityJudge()

def evaluate_rag_response(question, answer, context, ground_truth=None):
    """Evaluate a RAG response"""

    # Fast rule-based check first
    quick_check = simple_hallucination_check(answer, context)
    if quick_check['risk_level'] == 'high':
        print("⚠️  High hallucination risk detected!")

    # Full LLM evaluation (if ground truth available)
    if ground_truth:
        result = judge.evaluate(
            question=question,
            ai_answer=answer,
            ground_truth=ground_truth,
            context=context
        )
        return result

    return {'quick_check': quick_check}
```

## Troubleshooting

### "ANTHROPIC_API_KEY not found"
```bash
export ANTHROPIC_API_KEY='your-key-here'
# Or add to .env file
```

### "Module not found"
```bash
cd backend-python
pip install anthropic openai ollama
```

### "Judge returns errors"
- Check API key is valid
- Check you have API credits
- Try with lower temperature (0.0)
- Check prompt formatting

## Next Steps

1. ✅ Run `python test_evaluation.py` to see demos
2. ✅ Review [evaluations/README.md](backend-python/evaluations/README.md) for full docs
3. ✅ Add your own test cases to `golden_qa.json`
4. ✅ Integrate into CI/CD pipeline
5. ✅ Set up monitoring dashboard for metrics

## Resources

- **Code**: `backend-python/evaluations/`
- **Docs**: `backend-python/evaluations/README.md`
- **Test Script**: `backend-python/test_evaluation.py`
- **Config**: `backend-python/evaluations/eval_config.py`
- **LangSmith**: Track all evals in LangSmith dashboard (if enabled)

---

**Built with ❤️ for ML Engineer interviews!**
