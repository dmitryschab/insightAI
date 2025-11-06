#!/usr/bin/env python3
"""
Example script to test the LLM Evaluation System

This demonstrates how to use the LLM-as-judge evaluation framework
to evaluate RAG system responses.
"""
import json
import logging
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
env_path = Path(__file__).parent.parent / '.env'
if env_path.exists():
    load_dotenv(env_path)
    print(f"✓ Loaded environment from {env_path}")

from evaluations.judges.answer_quality_judge import AnswerQualityJudge
from evaluations.judges.hallucination_judge import HallucinationJudge, simple_hallucination_check
from evaluations.eval_config import JudgeModel

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_golden_dataset():
    """Load the golden Q&A dataset"""
    dataset_path = Path(__file__).parent / "evaluations" / "datasets" / "golden_qa.json"
    with open(dataset_path) as f:
        return json.load(f)


def example_1_answer_quality():
    """Example 1: Evaluate answer quality"""
    print("\n" + "="*80)
    print("EXAMPLE 1: Answer Quality Evaluation")
    print("="*80)

    # Initialize the judge (using Claude Sonnet as judge)
    judge = AnswerQualityJudge(
        judge_model=JudgeModel.CLAUDE_SONNET,
        temperature=0.0
    )

    # Sample test case
    question = "What are the three main types of machine learning?"
    ground_truth = "The three main types of machine learning are supervised learning, unsupervised learning, and reinforcement learning."

    # AI answer to evaluate (simulating a RAG system response)
    ai_answer = """The three main types of machine learning are:
1. Supervised learning - where models learn from labeled data
2. Unsupervised learning - where models find patterns in unlabeled data
3. Reinforcement learning - where agents learn through trial and error

[Source: ML_Fundamentals.pdf, Chunk 5]"""

    context = "Retrieved chunk: Machine learning can be categorized into three main types: supervised learning (learning from labeled examples), unsupervised learning (finding patterns in unlabeled data), and reinforcement learning (learning through interaction with environment)."

    # Evaluate
    print(f"\nQuestion: {question}")
    print(f"\nGround Truth: {ground_truth}")
    print(f"\nAI Answer: {ai_answer}")
    print("\nEvaluating with LLM-as-judge...")

    result = judge.evaluate(
        question=question,
        ai_answer=ai_answer,
        ground_truth=ground_truth,
        context=context
    )

    # Display results
    print("\n📊 EVALUATION RESULTS:")
    print(f"  Correctness Score:  {result['correctness_score']}/5")
    print(f"  Completeness Score: {result['completeness_score']}/5")
    print(f"  Citation Score:     {result['citation_score']}/5")
    print(f"  Faithfulness Score: {result['faithfulness_score']}/5")
    print(f"  Overall Score:      {result['overall_score']:.2f}/5")
    print(f"\n💭 Reasoning: {result['reasoning']}")


def example_2_hallucination_detection():
    """Example 2: Detect hallucinations"""
    print("\n" + "="*80)
    print("EXAMPLE 2: Hallucination Detection")
    print("="*80)

    # Initialize hallucination judge
    judge = HallucinationJudge(
        judge_model=JudgeModel.CLAUDE_SONNET,
        temperature=0.0
    )

    # Test case 1: Clean answer (no hallucination)
    print("\n--- Test Case 1: Clean Answer ---")
    question1 = "What is supervised learning?"
    ai_answer1 = "Supervised learning is a type of machine learning where models learn from labeled training data. [Source: ML_Guide.pdf, Chunk 3]"
    context1 = "Supervised learning: A machine learning approach where the training data includes labels or target outputs."

    result1 = judge.evaluate(question1, ai_answer1, context1)

    print(f"Question: {question1}")
    print(f"AI Answer: {ai_answer1}")
    print(f"\n🔍 Hallucination Detected: {result1['has_hallucination']}")
    print(f"   Confidence: {result1['confidence']}")
    print(f"   Explanation: {result1['explanation']}")

    # Test case 2: Answer with hallucination
    print("\n--- Test Case 2: Answer with Hallucination ---")
    question2 = "What does the document say about quantum computing?"
    ai_answer2 = "The document explains that quantum computing uses qubits and superposition to achieve faster computation than classical computers."
    context2 = "Machine learning fundamentals: supervised, unsupervised, and reinforcement learning types."

    result2 = judge.evaluate(question2, ai_answer2, context2)

    print(f"Question: {question2}")
    print(f"AI Answer: {ai_answer2}")
    print(f"\n🔍 Hallucination Detected: {result2['has_hallucination']}")
    print(f"   Confidence: {result2['confidence']}")
    if result2['hallucinated_claims']:
        print(f"   Hallucinated Claims: {result2['hallucinated_claims']}")
    print(f"   Explanation: {result2['explanation']}")


def example_3_simple_hallucination_check():
    """Example 3: Fast rule-based hallucination check (no LLM)"""
    print("\n" + "="*80)
    print("EXAMPLE 3: Simple Rule-Based Hallucination Check (Fast, No LLM)")
    print("="*80)

    test_cases = [
        {
            "name": "Good answer with citation",
            "answer": "The model achieved 95% accuracy. [Source: Results.pdf, Chunk 2]",
            "context": "Our model achieved 95% accuracy on the test set."
        },
        {
            "name": "Suspicious: specific without citation",
            "answer": "John Smith invented the algorithm in 1987 and it achieved 99.7% accuracy.",
            "context": "The algorithm was developed for classification tasks."
        },
        {
            "name": "Good: declined to answer",
            "answer": "I could not find information about that topic in the provided documents.",
            "context": "Machine learning fundamentals document."
        }
    ]

    for case in test_cases:
        print(f"\n--- {case['name']} ---")
        result = simple_hallucination_check(case['answer'], case['context'])

        print(f"Answer: {case['answer']}")
        print(f"\n📈 Risk Analysis:")
        print(f"   Risk Level: {result['risk_level'].upper()}")
        print(f"   Has Citations: {result['has_citations']}")
        print(f"   Declined to Answer: {result['declined_to_answer']}")
        print(f"   Specifics without Citation: {result['has_specifics_without_citation']}")


def example_4_batch_evaluation():
    """Example 4: Batch evaluate golden dataset"""
    print("\n" + "="*80)
    print("EXAMPLE 4: Batch Evaluation with Golden Dataset")
    print("="*80)

    # Load golden dataset
    golden_data = load_golden_dataset()
    print(f"\nLoaded {len(golden_data)} test cases from golden dataset")

    # For demo purposes, just show how you would prepare the data
    # In real usage, you would:
    # 1. Run your RAG system on each question
    # 2. Collect the AI's answer
    # 3. Pass to the judge for evaluation

    print("\nExample test cases in dataset:")
    for i, item in enumerate(golden_data[:3], 1):
        print(f"\n{i}. ID: {item['id']}")
        print(f"   Question: {item['question']}")
        print(f"   Category: {item['category']}")
        print(f"   Difficulty: {item['difficulty']}")
        print(f"   Expected citations: {len(item['expected_citations'])}")

    print("\n💡 To evaluate your RAG system:")
    print("   1. Run each question through your RAG pipeline")
    print("   2. Collect the answer and context used")
    print("   3. Use judge.batch_evaluate() with the results")
    print("   4. Compare scores against thresholds (correctness >= 4.0, etc.)")


def main():
    """Run all examples"""
    print("\n" + "🎯"*40)
    print("InsightAI LLM Evaluation System - Demo")
    print("🎯"*40)

    try:
        # Check if API key is configured
        import os
        if not os.getenv('ANTHROPIC_API_KEY'):
            print("\n⚠️  WARNING: ANTHROPIC_API_KEY not found in environment")
            print("   Set it to use Claude as judge, or modify examples to use Ollama")
            print("   Example: export ANTHROPIC_API_KEY='your-key-here'")
            print("\n   Alternatively, you can use Ollama (free, local):")
            print("   judge = AnswerQualityJudge(judge_model=JudgeModel.OLLAMA_QWEN)")
            return

        # Run examples
        example_1_answer_quality()
        example_2_hallucination_detection()
        example_3_simple_hallucination_check()
        example_4_batch_evaluation()

        print("\n" + "="*80)
        print("✅ Demo complete! Check out:")
        print("   - evaluations/README.md for full documentation")
        print("   - evaluations/eval_config.py for configuration options")
        print("   - evaluations/judges/ for judge implementations")
        print("="*80 + "\n")

    except Exception as e:
        logger.error(f"Error running demo: {e}", exc_info=True)
        print(f"\n❌ Error: {e}")


if __name__ == "__main__":
    main()
