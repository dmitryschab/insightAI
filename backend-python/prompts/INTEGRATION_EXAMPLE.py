"""
Integration Example: How to use PromptManager in existing services

This file shows how to integrate the prompt versioning system
into your existing agent, RAG, and evaluation services.
"""

from prompts import PromptManager, Guardrails
from prompts.ab_testing.ab_test_manager import ABTestManager


# ============================================================================
# Example 1: Agent Service Integration
# ============================================================================

class AgentServiceWithPromptManager:
    """Example: Integrating PromptManager into AgentService"""

    def __init__(self, db, provider="ollama", prompt_version="latest", enable_ab_test=False):
        self.db = db
        self.provider = provider
        self.prompt_manager = PromptManager()
        self.guardrails = Guardrails()

        # A/B testing support
        self.ab_test_enabled = enable_ab_test
        if enable_ab_test:
            self.ab_manager = ABTestManager()
            self.active_experiment = self._get_active_experiment()

        # Load prompt
        if enable_ab_test and self.active_experiment:
            # Select variant for A/B test
            variant = self.ab_manager.select_variant(self.active_experiment.test_id)
            prompt_version = self.ab_manager.get_prompt_version(
                self.active_experiment.test_id,
                variant
            )
            self.current_variant = variant
            print(f"Using A/B test variant {variant}: v{prompt_version}")
        else:
            self.current_variant = None

        # Load prompt data
        self.prompt_data = self.prompt_manager.get("agent", version=prompt_version)

        # Configure LLM with prompt config
        config = self.prompt_manager.get_config(self.prompt_data)

        from langchain_community.chat_models import ChatOllama
        self.llm = ChatOllama(
            model="qwen2.5:7b",
            temperature=config.get("temperature", 0.7),
            # Add other config params from YAML
        )

        print(f"✅ Agent initialized with prompt v{self.prompt_data['version']}")

    def _get_active_experiment(self):
        """Get active A/B experiment for agent prompts"""
        experiments = self.ab_manager.list_active_experiments()
        for exp in experiments:
            if exp.category == "agent":
                return exp
        return None

    def chat(self, message: str):
        """Chat with guardrails and A/B testing"""
        # Validate input with guardrails
        input_violations = self.guardrails.validate_input(message)
        if input_violations:
            errors = [v for v in input_violations if v.severity == "error"]
            if errors:
                return {"error": "Input validation failed", "violations": errors}

        # ... existing chat logic ...
        # (Would use self.prompt_data["prompt"] instead of hardcoded prompt)

        # Simulate response
        response = {
            "answer": "Simulated answer with [Source: Doc.pdf, Chunk 5]",
            "latency_ms": 1250,
            "correctness_score": 4.5,
            "citation_accuracy": 0.95
        }

        # Validate output
        output_violations = self.guardrails.validate_output(
            response["answer"],
            require_citations=True,
            min_citations=1
        )

        if output_violations:
            response["guardrail_warnings"] = [
                {"rule": v.rule, "message": v.message}
                for v in output_violations
            ]

        # Record A/B test result
        if self.ab_test_enabled and self.active_experiment:
            self.ab_manager.record_result(
                test_id=self.active_experiment.test_id,
                variant=self.current_variant,
                metric_value=response["correctness_score"],
                latency_ms=response["latency_ms"],
                additional_metrics={
                    "citation_accuracy": response["citation_accuracy"]
                }
            )

        return response


# ============================================================================
# Example 2: RAG Service Integration
# ============================================================================

class RAGServiceWithPromptManager:
    """Example: Integrating PromptManager into RAG LLM Service"""

    def __init__(self, provider="ollama"):
        self.provider = provider
        self.prompt_manager = PromptManager()

    def generate_answer(self, query: str, context_chunks: list, prompt_version="1.0.0"):
        """Generate answer using versioned prompt"""

        # Load RAG prompt
        prompt_data = self.prompt_manager.get("rag", version=prompt_version)

        # Prepare context
        context = "\n\n".join([f"[Context {i+1}]\n{chunk}" for i, chunk in enumerate(context_chunks)])

        # Render prompt with variables
        rendered_prompt = self.prompt_manager.render(prompt_data, {
            "context": context,
            "question": query
        })

        # Get LLM config
        config = self.prompt_manager.get_config(prompt_data)

        print(f"Using RAG prompt v{prompt_data['version']} with temp={config['temperature']}")

        # ... actual LLM call here ...

        return "Generated answer"


# ============================================================================
# Example 3: Evaluation with PromptManager
# ============================================================================

class EvaluatorWithPromptManager:
    """Example: Using versioned judge prompts"""

    def __init__(self):
        self.prompt_manager = PromptManager()

    def evaluate_answer_quality(self, question, ai_answer, ground_truth, context):
        """Evaluate using versioned judge prompt"""

        # Load judge prompt
        judge_prompt_data = self.prompt_manager.get("judge", name="answer_quality")

        # Render with variables
        rendered = self.prompt_manager.render(judge_prompt_data, {
            "question": question,
            "ai_answer": ai_answer,
            "ground_truth": ground_truth,
            "context": context
        })

        # Get config for judge LLM
        config = self.prompt_manager.get_config(judge_prompt_data)

        print(f"Using judge prompt v{judge_prompt_data['version']}")
        print(f"Config: temperature={config['temperature']}")

        # ... call LLM with rendered prompt and config ...

        return {"correctness_score": 4.5, "overall_score": 4.3}


# ============================================================================
# Example 4: Complete A/B Test Workflow
# ============================================================================

def run_ab_test_example():
    """Complete example of A/B testing workflow"""

    # 1. Create experiment
    ab = ABTestManager()

    experiment = ab.create_experiment(
        name="Agent Prompt v2 Citation Improvement",
        category="agent",
        variant_a="1.0.0",  # Current version
        variant_b="2.0.0",  # New enhanced version
        metric="citation_accuracy",
        traffic_split=0.5,  # 50/50 split
        min_samples=30  # Need 30 samples per variant
    )

    print(f"✅ Created experiment: {experiment.test_id}")

    # 2. Simulate collecting results
    import random

    for i in range(60):  # 60 samples total
        variant = ab.select_variant(experiment.test_id)

        # Simulate metrics (v2 is better)
        if variant == "A":
            citation_acc = random.uniform(0.85, 0.92)  # v1 performance
            latency = random.uniform(1200, 1400)
        else:
            citation_acc = random.uniform(0.92, 0.98)  # v2 performance (better!)
            latency = random.uniform(1100, 1300)

        ab.record_result(
            test_id=experiment.test_id,
            variant=variant,
            metric_value=citation_acc,
            latency_ms=latency
        )

    # 3. Analyze results
    analysis = ab.analyze_results(experiment.test_id)

    print("\n📊 A/B Test Results:")
    print(f"Variant A (v1.0.0): {analysis['variant_a']['mean']:.3f} ± {analysis['variant_a']['std']:.3f}")
    print(f"Variant B (v2.0.0): {analysis['variant_b']['mean']:.3f} ± {analysis['variant_b']['std']:.3f}")
    print(f"\n🏆 Winner: {analysis['conclusion']['winner']}")
    print(f"📈 Improvement: {analysis['conclusion']['improvement_percent']:.1f}%")
    print(f"📉 P-value: {analysis['statistical_test']['p_value']:.4f}")
    print(f"\n💡 {analysis['conclusion']['recommendation']}")

    # 4. Complete experiment
    ab.complete_experiment(experiment.test_id)


# ============================================================================
# Example 5: Guardrails in Action
# ============================================================================

def guardrails_example():
    """Example of using guardrails"""

    guards = Guardrails()

    # Example 1: Input validation
    user_input = "What is machine learning?"
    violations = guards.validate_input(user_input)

    if not violations:
        print("✅ Input passed all guardrails")

    # Example 2: Output validation
    ai_output = "Machine learning is a subset of AI [Source: ML_Guide.pdf, Chunk 5]."
    violations = guards.validate_output(
        ai_output,
        require_citations=True,
        min_citations=1
    )

    if not violations:
        print("✅ Output passed all guardrails")
    else:
        for v in violations:
            print(f"{v.severity.upper()}: {v.message}")

    # Example 3: PII detection
    text_with_pii = "Contact me at john@example.com or 555-123-4567"
    violations = guards.validate_input(text_with_pii)

    if violations:
        print(f"⚠️  PII detected: {violations[0].message}")

        # Redact PII
        redacted = guards.redact_pii(text_with_pii)
        print(f"Redacted: {redacted}")

    # Example 4: Hallucination risk check
    context = "Short context"
    response = "This is a very long detailed response with specific numbers like 42% and dates from 2024 and names like John Smith."

    risk = guards.check_hallucination_risk(response, context)
    print(f"\n🔍 Hallucination Risk Assessment:")
    print(f"Risk Level: {risk['risk_level']}")
    print(f"Indicators: {risk['indicators']}")
    print(f"Has Citations: {risk['has_citations']}")


# ============================================================================
# Example 6: Version Comparison
# ============================================================================

def compare_prompt_versions():
    """Compare two prompt versions"""

    pm = PromptManager()

    # Compare v1 and v2
    comparison = pm.compare_versions("agent", "system", "1.0.0", "2.0.0")

    print("📊 Prompt Version Comparison:")
    print(f"\nVersion 1.0.0:")
    print(f"  Status: {comparison['version1']['status']}")
    print(f"  Performance: {comparison['version1']['performance']}")

    print(f"\nVersion 2.0.0:")
    print(f"  Status: {comparison['version2']['status']}")
    print(f"  Performance: {comparison['version2']['performance']}")

    print(f"\nPrompt Length Change: {comparison['prompt_diff']['length_change']} chars")


# ============================================================================
# Main - Run Examples
# ============================================================================

if __name__ == "__main__":
    print("=" * 80)
    print("PROMPT VERSIONING SYSTEM - INTEGRATION EXAMPLES")
    print("=" * 80)

    # print("\n1️⃣  Agent Service Integration")
    # agent = AgentServiceWithPromptManager(db=None, prompt_version="2.0.0")

    # print("\n2️⃣  RAG Service Integration")
    # rag = RAGServiceWithPromptManager()
    # rag.generate_answer("What is ML?", ["ML is a subset of AI"], prompt_version="1.0.0")

    print("\n3️⃣  Guardrails Example")
    guardrails_example()

    # print("\n4️⃣  A/B Testing Workflow")
    # run_ab_test_example()

    print("\n5️⃣  Version Comparison")
    compare_prompt_versions()

    print("\n" + "=" * 80)
    print("✅ Examples completed!")
    print("=" * 80)
