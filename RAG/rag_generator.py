"""LLM generation module using Ollama."""

import json
import logging
from typing import Optional

import httpx
from pydantic import BaseModel

from rag_config import (
    LLM_BASE_URL,
    LLM_MODEL,
    MAX_TOKENS,
    RAG_PROMPT_TEMPLATE,
    RAG_SYSTEM_PROMPT,
    TEMPERATURE,
)

logger = logging.getLogger(__name__)


class GenerationResult(BaseModel):
    answer: str
    model: str
    tokens_used: Optional[int] = None
    finish_reason: Optional[str] = None


class Generator:
    """Generates answers using Ollama LLM."""

    def __init__(self, model: str = LLM_MODEL, base_url: str = LLM_BASE_URL):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(timeout=300.0)

    def _ollama_generate(self, prompt: str, system: str = "") -> dict:
        """Call Ollama generate API."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": system,
            "options": {
                "temperature": TEMPERATURE,
                "num_predict": MAX_TOKENS,
            },
            "stream": False,
        }
        resp = self.client.post(f"{self.base_url}/api/generate", json=payload)
        resp.raise_for_status()
        return resp.json()

    def _ollama_chat(self, messages: list) -> dict:
        """Call Ollama chat API."""
        payload = {
            "model": self.model,
            "messages": messages,
            "options": {
                "temperature": TEMPERATURE,
                "num_predict": MAX_TOKENS,
            },
            "stream": False,
        }
        resp = self.client.post(f"{self.base_url}/api/chat", json=payload)
        resp.raise_for_status()
        return resp.json()

    def generate(self, context: str, question: str) -> GenerationResult:
        """Generate answer from context and question."""
        prompt = RAG_PROMPT_TEMPLATE.format(context=context, question=question)

        try:
            result = self._ollama_generate(prompt, system=RAG_SYSTEM_PROMPT)
            answer = result.get("response", "").strip()
            if not answer:
                answer = "No response generated."
            return GenerationResult(
                answer=answer,
                model=self.model,
                tokens_used=result.get("eval_count"),
                finish_reason="stop" if not result.get("done", True) else "complete",
            )
        except httpx.HTTPError as e:
            logger.error(f"Ollama request failed: {e}")
            return GenerationResult(
                answer=f"Error contacting LLM: {e}",
                model=self.model,
                finish_reason="error",
            )

    def chat_generate(self, context: str, question: str) -> GenerationResult:
        """Generate answer using chat API."""
        messages = [
            {"role": "system", "content": RAG_SYSTEM_PROMPT},
            {"role": "user", "content": RAG_PROMPT_TEMPLATE.format(context=context, question=question)},
        ]

        try:
            result = self._ollama_chat(messages)
            answer = result.get("message", {}).get("content", "").strip()
            if not answer:
                answer = "No response generated."
            return GenerationResult(
                answer=answer,
                model=self.model,
                tokens_used=result.get("eval_count"),
                finish_reason="complete",
            )
        except httpx.HTTPError as e:
            logger.error(f"Ollama chat request failed: {e}")
            return GenerationResult(
                answer=f"Error contacting LLM: {e}",
                model=self.model,
                finish_reason="error",
            )

    def health_check(self) -> bool:
        """Check if Ollama is running."""
        try:
            resp = self.client.get(f"{self.base_url}/api/tags", timeout=5.0)
            return resp.status_code == 200
        except Exception:
            return False
