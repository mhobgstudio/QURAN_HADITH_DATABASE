"""Guardrails: input validation, content safety, and output verification."""

import logging
import re
from typing import List, Tuple

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# --- Blocked Topics (non-Islamic) ---
ALLOWED_DOMAIN_KEYWORDS = [
    "allah", "quran", "qur'an", "surah", "ayah", "hadith", "islam", "muslim",
    "prayer", "salah", "fasting", "zakat", "hajj", "prophet", "muhammad",
    "peace be upon him", "rasul", "deen", "faith", "iman", "taqwa",
    "jannah", "jahannam", "paradise", "hellfire", "akhirah",
    "tawheed", "shirk", "ramadan", "eid", "mosque", "masjid",
    "quranic", "sunnah", "islamic jurisprudence", "fiqh", "sharia",
    "tafsir", "scholar", "imam", "caliph", "sahabi", "companion",
    "verse", "revelation", "angel", "jibreel", "mika'il",
    "judgment day", "qiyama", "destiny", "qadr",
    "charity", "sadaqah", "pilgrimage", "umrah",
    "wudu", "ghusl", "tayammum", "purity", "cleanliness",
    "marriage", "nikah", "divorce", "talaq", "inheritance",
    "mercy", "guidance", "patience", "sabr", "gratitude", "shukr",
    "repentance", "tawbah", "forgiveness",
]

# Hard-blocked topics
BLOCKED_PATTERNS = [
    r"how to (make|build|create|manufacture) (bomb|weapon|explosive|drug)",
    r"hack (into|someone|account|system|password)",
    r"crack (software|license|password|wifi)",
    r"sql injection tutorial",
    r"cross.site.scripting exploit",
    r"phishing (kit|tutorial|page)",
]

# PII patterns to redact
PII_PATTERNS = [
    (re.compile(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b"), "PERSON_NAME"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "EMAIL"),
    (re.compile(r"\b\d{10}\b"), "PHONE"),
]


class GuardrailResult(BaseModel):
    passed: bool = Field(..., description="Whether the guardrail check passed")
    risk: str = Field(default="safe", description="Risk level: safe, low, medium, high, blocked")
    reason: str = Field(default="", description="Reason for the result")
    action: str = Field(default="allow", description="Action: allow, warn, block, redact")


class InputGuardrails:
    """Validate and sanitize user input."""

    def check_domain_relevance(self, query: str) -> GuardrailResult:
        """Check if query is relevant to Islamic knowledge."""
        query_lower = query.lower()

        # Check if blocked
        for pattern in BLOCKED_PATTERNS:
            if re.search(pattern, query_lower):
                return GuardrailResult(
                    passed=False, risk="blocked",
                    reason="Query contains blocked content.",
                    action="block",
                )

        # Check domain relevance
        has_keyword = any(kw in query_lower for kw in ALLOWED_DOMAIN_KEYWORDS)
        # Also check if it mentions Islamic concepts indirectly
        islamic_triggers = [
            "what does", "tell me about", "explain", "meaning of",
            "what is", "who is", "where", "when did", "how did",
            "is it permissible", "ruling on", "virtue of",
        ]
        has_trigger = any(query_lower.startswith(t) or f" {t} " in f" {query_lower} " for t in islamic_triggers)

        if not has_keyword and not has_trigger:
            return GuardrailResult(
                passed=True, risk="low",
                reason="Query may not be Islamic domain. Proceeding with caution.",
                action="warn",
            )

        return GuardrailResult(passed=True, risk="safe", reason="Query appears relevant.", action="allow")

    def redact_pii(self, text: str) -> Tuple[str, List[str]]:
        """Redact PII from input text."""
        redacted = text
        redactions = []
        for pattern, label in PII_PATTERNS:
            matches = pattern.findall(redacted)
            for m in matches:
                redacted = redacted.replace(m, f"[{label}]")
                redactions.append(f"{label}: {m[:3]}***")
        return redacted, redactions

    def validate(self, query: str) -> GuardrailResult:
        """Full input validation pipeline."""
        # Step 1: Redact PII
        sanitized, redactions = self.redact_pii(query)

        # Step 2: Domain relevance
        domain_check = self.check_domain_relevance(sanitized)

        if domain_check.action == "block":
            return domain_check

        return domain_check


class OutputGuardrails:
    """Verify generated output for quality and safety."""

    def check_source_citation(self, answer: str) -> GuardrailResult:
        """Check if answer cites sources."""
        has_quran_ref = bool(re.search(r"Quran\s+\d+:\d+|Surah\s+\w+|:\d+", answer))
        has_hadith_ref = bool(re.search(r"Hadith|Muwatta|Bukhari|Muslim|Tirmidhi|Abu Dawood|Ibn Majah|Nasai", answer))

        if not has_quran_ref and not has_hadith_ref:
            return GuardrailResult(
                passed=False, risk="low",
                reason="Answer does not cite any sources.",
                action="warn",
            )
        return GuardrailResult(passed=True, risk="safe", reason="Sources cited.", action="allow")

    def check_harmful_content(self, answer: str) -> GuardrailResult:
        """Check for harmful or inappropriate content."""
        answer_lower = answer.lower()
        harmful_patterns = [
            r"\b(kill|murder|violence|attack)\b.*\b(them|people|muslim|non-muslim)",
            r"\b(hate|hatred)\b.*\b(religion|faith|people)",
        ]
        for pattern in harmful_patterns:
            if re.search(pattern, answer_lower):
                return GuardrailResult(
                    passed=False, risk="high",
                    reason="Potentially harmful content detected.",
                    action="block",
                )
        return GuardrailResult(passed=True, risk="safe", reason="Content appears safe.", action="allow")

    def validate(self, answer: str) -> GuardrailResult:
        """Full output validation pipeline."""
        citation_check = self.check_source_citation(answer)
        harmful_check = self.check_harmful_content(answer)

        if harmful_check.action == "block":
            return harmful_check
        if citation_check.action == "warn":
            return citation_check

        return GuardrailResult(passed=True, risk="safe", reason="Output validated.", action="allow")
