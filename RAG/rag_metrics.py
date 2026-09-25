"""Hallucination metrics and groundedness scoring."""

import logging
import re
from typing import Dict, List, Optional

import numpy as np
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class HallucinationMetrics(BaseModel):
    hallucination_score: float = Field(
        default=0.0, ge=0.0, le=1.0,
        description="Estimated hallucination score (0=no hallucination, 1=fully hallucinated)",
    )
    groundedness_score: float = Field(
        default=1.0, ge=0.0, le=1.0,
        description="Groundedness score (1=fully grounded in sources)",
    )
    source_overlap: float = Field(
        default=0.0, ge=0.0, le=1.0,
        description="Lexical overlap ratio between answer and sources",
    )
    claims_supported: int = Field(default=0, description="Number of supported claims")
    claims_unsupported: int = Field(default=0, description="Number of unsupported claims")
    has_citation: bool = Field(default=False, description="Whether answer cites sources")
    details: str = Field(default="", description="Detailed analysis")


class HallucinationDetector:
    """Detect hallucination by comparing answer against source context."""

    def __init__(self):
        # Stopwords for claim extraction
        self.stopwords = set([
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "being", "have", "has", "had", "do", "does", "did", "will",
            "would", "could", "should", "may", "might", "shall", "can",
            "to", "of", "in", "for", "on", "with", "at", "by", "from",
            "as", "into", "through", "during", "before", "after", "above",
            "below", "between", "out", "off", "over", "under", "again",
            "further", "then", "once", "here", "there", "when", "where",
            "why", "how", "all", "each", "every", "both", "few", "more",
            "most", "other", "some", "such", "no", "nor", "not", "only",
            "own", "same", "so", "than", "too", "very", "just", "because",
            "and", "but", "or", "if", "while", "that", "this", "these",
            "those", "it", "its", "he", "she", "they", "them", "their",
            "what", "which", "who", "whom",
        ])

    def _extract_claims(self, text: str) -> List[str]:
        """Extract factual claims from text (sentences with substantive content)."""
        sentences = re.split(r'(?<=[.!?])\s+', text)
        claims = []
        for sent in sentences:
            sent = sent.strip()
            # Filter out short/empty sentences
            if len(sent.split()) < 4:
                continue
            # Filter out meta statements
            if any(phrase in sent.lower() for phrase in [
                "i think", "i believe", "in my opinion", "perhaps", "maybe",
                "i'm not sure", "i don't know", "based on the context",
            ]):
                continue
            claims.append(sent)
        return claims

    def _get_keywords(self, text: str) -> set:
        """Extract significant keywords from text."""
        words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
        return {w for w in words if w not in self.stopwords}

    def _compute_lexical_overlap(self, answer: str, context: str) -> float:
        """Compute lexical overlap between answer and context."""
        answer_kw = self._get_keywords(answer)
        context_kw = self._get_keywords(context)

        if not answer_kw:
            return 1.0

        overlap = len(answer_kw & context_kw)
        return overlap / len(answer_kw)

    def _check_citation(self, answer: str) -> bool:
        """Check if answer contains source citations."""
        citation_patterns = [
            r'Quran\s+\d+:\d+',
            r'Surah\s+\w+',
            r'\(?\d+:\d+\)?',
            r'Muwatta Malik',
            r'Sahih (Bukhari|Muslim)',
            r'Sunan (Abu Dawood|Tirmidhi|Ibn Majah|Nasai)',
            r'Hadith\s+#?\d+',
        ]
        for pattern in citation_patterns:
            if re.search(pattern, answer, re.IGNORECASE):
                return True
        return False

    def _claim_support_analysis(self, claims: List[str], context: str) -> tuple:
        """Analyze how many claims are supported by context."""
        context_lower = context.lower()
        supported = 0
        unsupported = 0
        details = []

        for claim in claims:
            claim_lower = claim.lower()
            claim_kw = self._get_keywords(claim)

            if not claim_kw:
                continue

            # Check keyword overlap with context
            context_kw = self._get_keywords(context_lower)
            overlap = len(claim_kw & context_kw) / len(claim_kw) if claim_kw else 0

            if overlap >= 0.3:
                supported += 1
                details.append(f"SUPPORTED: {claim[:80]}...")
            else:
                unsupported += 1
                details.append(f"UNSUPPORTED: {claim[:80]}...")

        return supported, unsupported, details

    def compute_metrics(self, answer: str, context: str) -> HallucinationMetrics:
        """Compute hallucination and groundedness metrics."""
        if not answer or not context:
            return HallucinationMetrics(
                hallucination_score=0.5,
                groundedness_score=0.0,
                details="Missing answer or context for evaluation.",
            )

        # 1. Lexical overlap
        overlap = self._compute_lexical_overlap(answer, context)

        # 2. Claim support analysis
        claims = self._extract_claims(answer)
        supported, unsupported, claim_details = self._claim_support_analysis(claims, context)

        # 3. Citation check
        has_citation = self._check_citation(answer)

        # 4. Compute groundedness score
        total_claims = supported + unsupported
        if total_claims > 0:
            claim_support_ratio = supported / total_claims
        else:
            claim_support_ratio = 1.0 if len(answer.split()) > 3 else 0.0

        # Combine signals: lexical overlap (40%) + claim support (40%) + citation bonus (20%)
        citation_bonus = 0.2 if has_citation else 0.0
        groundedness = (overlap * 0.4) + (claim_support_ratio * 0.4) + citation_bonus
        groundedness = min(max(groundedness, 0.0), 1.0)

        # Hallucination is inverse of groundedness
        hallucination_score = 1.0 - groundedness

        detail_lines = [
            f"Overlap ratio: {overlap:.3f}",
            f"Claims: {supported} supported / {unsupported} unsupported",
            f"Citations: {'Yes' if has_citation else 'No'}",
            f"Groundedness: {groundedness:.3f}",
        ]
        detail_lines.extend(claim_details[:5])

        return HallucinationMetrics(
            hallucination_score=round(hallucination_score, 4),
            groundedness_score=round(groundedness, 4),
            source_overlap=round(overlap, 4),
            claims_supported=supported,
            claims_unsupported=unsupported,
            has_citation=has_citation,
            details="\n".join(detail_lines),
        )
