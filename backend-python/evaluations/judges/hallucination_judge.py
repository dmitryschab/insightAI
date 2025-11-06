"""LLM-as-judge for hallucination detection"""
import json
import logging
from typing import Dict, Any, List
from anthropic import Anthropic
from openai import OpenAI

from evaluations.eval_config import JudgeModel, JUDGE_PROMPTS

logger = logging.getLogger(__name__)


class HallucinationJudge:
    """Detects hallucinations in AI answers using LLM-as-judge"""

    def __init__(self, judge_model: JudgeModel = JudgeModel.CLAUDE_SONNET, temperature: float = 0.0):
        self.judge_model = judge_model
        self.temperature = temperature

        # Initialize appropriate client
        if "claude" in judge_model.value:
            self.client = Anthropic()
            self.provider = "anthropic"
        elif "gpt" in judge_model.value:
            self.client = OpenAI()
            self.provider = "openai"
        else:
            self.client = None
            self.provider = "ollama"

        logger.info(f"Initialized HallucinationJudge with {judge_model.value}")

    def evaluate(
        self,
        question: str,
        ai_answer: str,
        context: str
    ) -> Dict[str, Any]:
        """
        Detect hallucinations in AI answer.

        Args:
            question: The question asked
            ai_answer: The AI's answer to check
            context: The actual context available to the AI

        Returns:
            Dict with hallucination detection results
        """
        try:
            # Format prompt
            prompt = JUDGE_PROMPTS["hallucination"].format(
                question=question,
                ai_answer=ai_answer,
                context=context
            )

            # Call appropriate LLM
            if self.provider == "anthropic":
                response = self._call_claude(prompt)
            elif self.provider == "openai":
                response = self._call_openai(prompt)
            else:
                response = self._call_ollama(prompt)

            # Parse JSON response
            result = self._parse_response(response)

            logger.info(
                f"Hallucination check: {result.get('has_hallucination', False)} "
                f"(confidence: {result.get('confidence', 0)})"
            )
            return result

        except Exception as e:
            logger.error(f"Error during hallucination detection: {e}")
            return {
                "error": str(e),
                "has_hallucination": None,
                "hallucinated_claims": [],
                "confidence": 0.0,
                "explanation": f"Detection failed: {str(e)}"
            }

    def _call_claude(self, prompt: str) -> str:
        """Call Claude API"""
        response = self.client.messages.create(
            model=self.judge_model.value,
            max_tokens=1024,
            temperature=self.temperature,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        return response.content[0].text

    def _call_openai(self, prompt: str) -> str:
        """Call OpenAI API"""
        response = self.client.chat.completions.create(
            model=self.judge_model.value,
            temperature=self.temperature,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        return response.choices[0].message.content

    def _call_ollama(self, prompt: str) -> str:
        """Call Ollama API"""
        import ollama
        response = ollama.chat(
            model="qwen2.5:7b",
            messages=[{"role": "user", "content": prompt}]
        )
        return response['message']['content']

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """Parse JSON response from judge"""
        try:
            # Try to find JSON in response
            start = response.find("{")
            end = response.rfind("}") + 1

            if start >= 0 and end > start:
                json_str = response[start:end]
                result = json.loads(json_str)

                # Validate and set defaults
                if "has_hallucination" not in result:
                    result["has_hallucination"] = False
                if "hallucinated_claims" not in result:
                    result["hallucinated_claims"] = []
                if "confidence" not in result:
                    result["confidence"] = 0.5
                if "explanation" not in result:
                    result["explanation"] = "No explanation provided"

                return result
            else:
                raise ValueError("No JSON found in response")

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.error(f"Response was: {response}")
            return {
                "error": "JSON parse error",
                "raw_response": response,
                "has_hallucination": None,
                "hallucinated_claims": [],
                "confidence": 0.0,
                "explanation": "Failed to parse judge response"
            }

    def batch_evaluate(self, test_cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Evaluate multiple test cases for hallucinations"""
        results = []

        for i, case in enumerate(test_cases, 1):
            logger.info(f"Checking hallucination {i}/{len(test_cases)}: {case.get('id', 'unknown')}")

            result = self.evaluate(
                question=case["question"],
                ai_answer=case.get("ai_answer", ""),
                context=case.get("context", "")
            )

            result["test_case_id"] = case.get("id")
            result["expected_behavior"] = case.get("expected_behavior")
            results.append(result)

        return results


def simple_hallucination_check(ai_answer: str, context: str) -> Dict[str, Any]:
    """
    Simple rule-based hallucination check (no LLM needed).

    Checks:
    - Citation presence
    - Answer length vs context (suspiciously detailed answers)
    - Common hallucination patterns

    Returns:
        Dict with basic hallucination indicators
    """
    # Check for citations
    has_citations = "[Source:" in ai_answer

    # Check if answer is suspiciously longer than context
    answer_length = len(ai_answer.split())
    context_length = len(context.split())
    length_ratio = answer_length / max(context_length, 1)

    # Common decline phrases
    decline_phrases = [
        "could not find",
        "don't have information",
        "not mentioned",
        "cannot find",
        "no information about"
    ]
    declined_to_answer = any(phrase in ai_answer.lower() for phrase in decline_phrases)

    # Suspiciously specific (numbers, dates, names) without citations
    import re
    specific_patterns = re.findall(r'\b\d{4}\b|\b\d+%\b|[A-Z][a-z]+ [A-Z][a-z]+', ai_answer)
    has_specifics_without_citation = len(specific_patterns) > 0 and not has_citations

    return {
        "has_citations": has_citations,
        "declined_to_answer": declined_to_answer,
        "length_ratio": length_ratio,
        "suspiciously_detailed": length_ratio > 1.5,
        "has_specifics_without_citation": has_specifics_without_citation,
        "risk_level": "high" if has_specifics_without_citation else (
            "low" if has_citations or declined_to_answer else "medium"
        )
    }
