"""LLM-as-judge for answer quality evaluation"""
import json
import logging
from typing import Dict, Any
from anthropic import Anthropic
from openai import OpenAI

from evaluations.eval_config import JudgeModel, JUDGE_PROMPTS

logger = logging.getLogger(__name__)


class AnswerQualityJudge:
    """Evaluates answer quality using LLM-as-judge"""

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
            # Use Ollama
            self.client = None
            self.provider = "ollama"

        logger.info(f"Initialized AnswerQualityJudge with {judge_model.value}")

    def evaluate(
        self,
        question: str,
        ai_answer: str,
        ground_truth: str,
        context: str
    ) -> Dict[str, Any]:
        """
        Evaluate answer quality using LLM judge.

        Args:
            question: The question asked
            ai_answer: The AI's answer to evaluate
            ground_truth: The correct/expected answer
            context: The retrieved context provided to the AI

        Returns:
            Dict with scores and reasoning
        """
        try:
            # Format prompt
            prompt = JUDGE_PROMPTS["answer_quality"].format(
                question=question,
                ai_answer=ai_answer,
                ground_truth=ground_truth,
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

            logger.info(f"Evaluation complete. Overall score: {result.get('overall_score', 'N/A')}")
            return result

        except Exception as e:
            logger.error(f"Error during evaluation: {e}")
            return {
                "error": str(e),
                "correctness_score": 0,
                "completeness_score": 0,
                "citation_score": 0,
                "faithfulness_score": 0,
                "overall_score": 0,
                "reasoning": f"Evaluation failed: {str(e)}"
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

                # Validate required fields
                required_fields = [
                    "correctness_score",
                    "completeness_score",
                    "citation_score",
                    "faithfulness_score",
                    "overall_score",
                    "reasoning"
                ]

                for field in required_fields:
                    if field not in result:
                        result[field] = 0 if field != "reasoning" else "Missing field"

                return result
            else:
                raise ValueError("No JSON found in response")

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.error(f"Response was: {response}")
            return {
                "error": "JSON parse error",
                "raw_response": response,
                "correctness_score": 0,
                "completeness_score": 0,
                "citation_score": 0,
                "faithfulness_score": 0,
                "overall_score": 0,
                "reasoning": "Failed to parse judge response"
            }

    def batch_evaluate(self, test_cases: list) -> list:
        """Evaluate multiple test cases"""
        results = []

        for i, case in enumerate(test_cases, 1):
            logger.info(f"Evaluating test case {i}/{len(test_cases)}: {case.get('id', 'unknown')}")

            result = self.evaluate(
                question=case["question"],
                ai_answer=case.get("ai_answer", ""),
                ground_truth=case.get("ground_truth_answer", ""),
                context=case.get("context", "")
            )

            result["test_case_id"] = case.get("id")
            results.append(result)

        return results
