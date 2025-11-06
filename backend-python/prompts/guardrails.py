"""Guardrails for prompt safety, validation, and content moderation"""
import re
import logging
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class GuardrailViolation:
    """Represents a guardrail violation"""
    rule: str
    severity: str  # "error", "warning", "info"
    message: str
    details: Dict[str, any] = None


class Guardrails:
    """
    Safety and validation guardrails for prompts and responses.

    Features:
    - Input/output length limits
    - PII detection and redaction
    - Profanity filtering
    - Citation format validation
    - Rate limiting hooks
    - Content safety checks
    """

    def __init__(self):
        self.max_input_length = 10000  # characters
        self.max_output_length = 5000
        self.min_output_length = 10

        # Citation pattern
        self.citation_pattern = re.compile(
            r'\[Source:\s*([^,]+),\s*Chunk\s*(\d+)(?:,\s*Page\s*(\d+))?\]'
        )

        # PII patterns (simplified)
        self.pii_patterns = {
            "email": re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'),
            "phone": re.compile(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'),
            "ssn": re.compile(r'\b\d{3}-\d{2}-\d{4}\b'),
            "credit_card": re.compile(r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b')
        }

        # Profanity list (basic - expand as needed)
        self.profanity_list = [
            # Add your profanity words here
            # For production, use a comprehensive library like better-profanity
        ]

        logger.info("Guardrails initialized")

    def validate_input(self, text: str, context: str = "input") -> List[GuardrailViolation]:
        """
        Validate input text against guardrails.

        Args:
            text: Input text to validate
            context: Context for violation messages

        Returns:
            List of violations (empty if all pass)
        """
        violations = []

        # Length check
        if len(text) > self.max_input_length:
            violations.append(GuardrailViolation(
                rule="max_input_length",
                severity="error",
                message=f"{context} exceeds maximum length of {self.max_input_length} chars",
                details={"length": len(text), "max": self.max_input_length}
            ))

        # PII detection
        pii_found = self._detect_pii(text)
        if pii_found:
            violations.append(GuardrailViolation(
                rule="pii_detected",
                severity="warning",
                message=f"PII detected in {context}: {', '.join(pii_found.keys())}",
                details={"pii_types": list(pii_found.keys())}
            ))

        # Profanity check
        if self._contains_profanity(text):
            violations.append(GuardrailViolation(
                rule="profanity",
                severity="warning",
                message=f"Profanity detected in {context}",
                details={}
            ))

        return violations

    def validate_output(
        self,
        text: str,
        require_citations: bool = True,
        min_citations: int = 0
    ) -> List[GuardrailViolation]:
        """
        Validate output text against guardrails.

        Args:
            text: Output text to validate
            require_citations: Whether citations are required
            min_citations: Minimum number of citations required

        Returns:
            List of violations
        """
        violations = []

        # Length checks
        if len(text) > self.max_output_length:
            violations.append(GuardrailViolation(
                rule="max_output_length",
                severity="error",
                message=f"Output exceeds maximum length of {self.max_output_length} chars",
                details={"length": len(text)}
            ))

        if len(text) < self.min_output_length:
            violations.append(GuardrailViolation(
                rule="min_output_length",
                severity="warning",
                message=f"Output below minimum length of {self.min_output_length} chars",
                details={"length": len(text)}
            ))

        # Citation validation
        citations = self._extract_citations(text)
        if require_citations and len(citations) < min_citations:
            violations.append(GuardrailViolation(
                rule="insufficient_citations",
                severity="error",
                message=f"Insufficient citations: found {len(citations)}, required {min_citations}",
                details={"found": len(citations), "required": min_citations}
            ))

        # Validate citation format
        invalid_citations = self._validate_citation_format(text)
        if invalid_citations:
            violations.append(GuardrailViolation(
                rule="invalid_citation_format",
                severity="warning",
                message="Invalid citation format detected",
                details={"invalid_citations": invalid_citations}
            ))

        return violations

    def _detect_pii(self, text: str) -> Dict[str, List[str]]:
        """Detect PII in text"""
        found = {}
        for pii_type, pattern in self.pii_patterns.items():
            matches = pattern.findall(text)
            if matches:
                found[pii_type] = matches
        return found

    def _contains_profanity(self, text: str) -> bool:
        """Check if text contains profanity"""
        text_lower = text.lower()
        return any(word in text_lower for word in self.profanity_list)

    def _extract_citations(self, text: str) -> List[Dict[str, str]]:
        """Extract all citations from text"""
        matches = self.citation_pattern.findall(text)
        citations = []
        for match in matches:
            citations.append({
                "document": match[0].strip(),
                "chunk": match[1],
                "page": match[2] if len(match) > 2 and match[2] else None
            })
        return citations

    def _validate_citation_format(self, text: str) -> List[str]:
        """Find citations with invalid format"""
        # Look for [Source: but not matching full pattern
        potential_citations = re.findall(r'\[Source:[^\]]+\]', text)
        invalid = []

        for citation in potential_citations:
            if not self.citation_pattern.match(citation):
                invalid.append(citation)

        return invalid

    def redact_pii(self, text: str, replacement: str = "[REDACTED]") -> str:
        """Redact PII from text"""
        redacted = text
        for pii_type, pattern in self.pii_patterns.items():
            redacted = pattern.sub(replacement, redacted)
        return redacted

    def check_hallucination_risk(self, text: str, context: str) -> Dict[str, any]:
        """
        Simple rule-based hallucination risk assessment.

        Returns:
            Dict with risk_level and indicators
        """
        citations = self._extract_citations(text)
        has_citations = len(citations) > 0

        # Check for specific patterns that indicate hallucination
        specific_patterns = [
            r'\b\d{4}\b',  # Years
            r'\b\d+%\b',  # Percentages
            r'\b[A-Z][a-z]+ [A-Z][a-z]+\b',  # Proper names
        ]

        specifics_count = sum(
            len(re.findall(pattern, text))
            for pattern in specific_patterns
        )

        # Length ratio check
        text_length = len(text.split())
        context_length = len(context.split()) if context else 1
        length_ratio = text_length / max(context_length, 1)

        # Assess risk
        risk_indicators = []
        if specifics_count > 5 and not has_citations:
            risk_indicators.append("many_specifics_without_citations")

        if length_ratio > 1.5:
            risk_indicators.append("response_much_longer_than_context")

        if not has_citations and "i could not find" not in text.lower():
            risk_indicators.append("no_citations_and_no_decline")

        # Determine risk level
        if len(risk_indicators) >= 2:
            risk_level = "high"
        elif len(risk_indicators) == 1:
            risk_level = "medium"
        else:
            risk_level = "low"

        return {
            "risk_level": risk_level,
            "indicators": risk_indicators,
            "has_citations": has_citations,
            "citation_count": len(citations),
            "specifics_count": specifics_count,
            "length_ratio": round(length_ratio, 2)
        }

    def enforce(
        self,
        text: str,
        is_input: bool = True,
        require_citations: bool = False,
        allow_warnings: bool = True
    ) -> Tuple[bool, List[GuardrailViolation]]:
        """
        Enforce guardrails on text.

        Args:
            text: Text to check
            is_input: Whether this is input (True) or output (False)
            require_citations: Whether citations are required (output only)
            allow_warnings: Whether to allow warnings (only block on errors)

        Returns:
            (passed, violations) tuple
        """
        if is_input:
            violations = self.validate_input(text)
        else:
            violations = self.validate_output(text, require_citations=require_citations)

        # Check if we should block
        if allow_warnings:
            errors = [v for v in violations if v.severity == "error"]
            passed = len(errors) == 0
        else:
            passed = len(violations) == 0

        return passed, violations


# Singleton instance
_guardrails = None

def get_guardrails() -> Guardrails:
    """Get or create singleton Guardrails instance"""
    global _guardrails
    if _guardrails is None:
        _guardrails = Guardrails()
    return _guardrails
