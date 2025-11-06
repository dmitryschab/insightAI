"""Prompt templating system with variable substitution and composition"""
import re
from typing import Dict, List, Optional, Any


class PromptTemplate:
    """
    Advanced prompt templating with composition and variable substitution.

    Features:
    - Variable substitution with {var_name}
    - Template composition (combine multiple templates)
    - Few-shot example injection
    - Conditional sections
    """

    def __init__(self, template: str, name: str = ""):
        """
        Initialize template.

        Args:
            template: Template string with {variable} placeholders
            name: Optional name for the template
        """
        self.template = template
        self.name = name
        self._variables = self._extract_variables(template)

    def _extract_variables(self, template: str) -> List[str]:
        """Extract all {variable} placeholders from template"""
        return list(set(re.findall(r'\{(\w+)\}', template)))

    def render(self, **variables) -> str:
        """
        Render template with variables.

        Args:
            **variables: Variable values to substitute

        Returns:
            Rendered string

        Example:
            >>> template = PromptTemplate("Hello {name}, you are {age} years old")
            >>> template.render(name="Alice", age=30)
            "Hello Alice, you are 30 years old"
        """
        # Check for missing variables
        missing = set(self._variables) - set(variables.keys())
        if missing:
            raise ValueError(f"Missing template variables: {missing}")

        return self.template.format(**variables)

    def partial(self, **variables) -> 'PromptTemplate':
        """
        Create a new template with some variables pre-filled.

        Args:
            **variables: Variables to pre-fill

        Returns:
            New PromptTemplate with variables substituted
        """
        partial_template = self.template
        for key, value in variables.items():
            partial_template = partial_template.replace(f"{{{key}}}", str(value))

        return PromptTemplate(partial_template, name=f"{self.name}_partial")

    def compose(self, other: 'PromptTemplate', separator: str = "\n\n") -> 'PromptTemplate':
        """
        Compose two templates together.

        Args:
            other: Another PromptTemplate to combine
            separator: String to join templates

        Returns:
            New combined template
        """
        combined = f"{self.template}{separator}{other.template}"
        return PromptTemplate(combined, name=f"{self.name}+{other.name}")

    @property
    def variables(self) -> List[str]:
        """Get list of variable placeholders in template"""
        return self._variables


# Pre-defined template components for common patterns
class TemplateComponents:
    """Common prompt template components"""

    CITATION_INSTRUCTION = PromptTemplate(
        "IMPORTANT: You MUST cite all facts using [Source: filename, Chunk X] format.",
        name="citation_instruction"
    )

    CONTEXT_PREFIX = PromptTemplate(
        "Context from documents:\n{context}\n",
        name="context_prefix"
    )

    QUESTION_FORMAT = PromptTemplate(
        "Question: {question}\n",
        name="question_format"
    )

    ANSWER_INSTRUCTION = PromptTemplate(
        "Please provide a comprehensive answer based on the context above.",
        name="answer_instruction"
    )

    NO_HALLUCINATION = PromptTemplate(
        "Do NOT use external knowledge. Only use information from the provided context.",
        name="no_hallucination"
    )

    DECLINE_IF_UNSURE = PromptTemplate(
        'If the context does not contain enough information, say "I could not find information about this in the documents."',
        name="decline_if_unsure"
    )


class FewShotTemplate:
    """Template for few-shot prompting"""

    def __init__(self, base_template: str):
        self.base_template = base_template
        self.examples: List[Dict[str, str]] = []

    def add_example(self, input_text: str, output_text: str):
        """Add a few-shot example"""
        self.examples.append({
            "input": input_text,
            "output": output_text
        })

    def render(self, **variables) -> str:
        """Render template with examples and variables"""
        # Build few-shot section
        few_shot = "\n\n".join([
            f"Example {i+1}:\nInput: {ex['input']}\nOutput: {ex['output']}"
            for i, ex in enumerate(self.examples)
        ])

        # Combine with base template
        if self.examples:
            full_template = f"{self.base_template}\n\nExamples:\n{few_shot}\n\nNow, your turn:"
        else:
            full_template = self.base_template

        return full_template.format(**variables)


def create_rag_prompt(
    question: str,
    context: str,
    include_citation_instruction: bool = True,
    custom_instructions: Optional[str] = None
) -> str:
    """
    Helper function to create a RAG prompt from components.

    Args:
        question: User's question
        context: Retrieved context
        include_citation_instruction: Whether to include citation requirements
        custom_instructions: Additional custom instructions

    Returns:
        Complete RAG prompt

    Example:
        >>> prompt = create_rag_prompt(
        ...     question="What is machine learning?",
        ...     context="ML is a subset of AI...",
        ...     include_citation_instruction=True
        ... )
    """
    components = []

    # Add citation instruction
    if include_citation_instruction:
        components.append(TemplateComponents.CITATION_INSTRUCTION.template)

    # Add custom instructions
    if custom_instructions:
        components.append(custom_instructions)

    # Add context
    components.append(TemplateComponents.CONTEXT_PREFIX.render(context=context))

    # Add question
    components.append(TemplateComponents.QUESTION_FORMAT.render(question=question))

    # Add answer instruction
    components.append(TemplateComponents.ANSWER_INSTRUCTION.template)

    return "\n\n".join(components)


def create_judge_prompt(
    question: str,
    ai_answer: str,
    ground_truth: str,
    context: str,
    judge_type: str = "answer_quality"
) -> str:
    """
    Helper function to create an LLM-as-judge prompt.

    Args:
        question: Original question
        ai_answer: AI's answer to evaluate
        ground_truth: Correct answer
        context: Context provided to AI
        judge_type: Type of judge (answer_quality, hallucination, citation)

    Returns:
        Complete judge prompt
    """
    if judge_type == "answer_quality":
        template = """Evaluate this AI answer on a 1-5 scale for:
- Correctness
- Completeness
- Citation Quality
- Faithfulness

Question: {question}
Ground Truth: {ground_truth}
AI Answer: {ai_answer}
Context: {context}

Provide scores and brief reasoning."""

    elif judge_type == "hallucination":
        template = """Detect hallucinations in this AI answer.

Question: {question}
AI Answer: {ai_answer}
Available Context: {context}

Identify any claims NOT supported by the context."""

    else:
        template = """Evaluate: {question}

AI Answer: {ai_answer}
Ground Truth: {ground_truth}
Context: {context}"""

    return template.format(
        question=question,
        ai_answer=ai_answer,
        ground_truth=ground_truth,
        context=context
    )
