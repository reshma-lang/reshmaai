from __future__ import annotations

from dataclasses import dataclass

from utils.config import AppConfig


@dataclass
class LLMResult:
    text: str
    provider: str


class LLMClient:
    def __init__(self, config: AppConfig):
        self.config = config
        self.provider = config.llm_provider
        self._model = self._load_model()

    @property
    def available(self) -> bool:
        return self._model is not None

    def generate(self, prompt: str, fallback: str = "") -> LLMResult:
        if not self._model:
            return LLMResult(text=fallback, provider="local")
        try:
            response = self._model.invoke(prompt)
            text = getattr(response, "content", str(response))
            return LLMResult(text=text.strip(), provider=self.provider)
        except Exception:
            return LLMResult(text=fallback, provider="local")

    def _load_model(self):
        if self.provider == "gemini" and self.config.google_api_key:
            try:
                from langchain_google_genai import ChatGoogleGenerativeAI

                return ChatGoogleGenerativeAI(
                    model=self.config.gemini_model,
                    google_api_key=self.config.google_api_key,
                    temperature=0.25,
                )
            except Exception:
                return None
        if self.provider == "groq" and self.config.groq_api_key:
            try:
                from langchain_groq import ChatGroq

                return ChatGroq(
                    model=self.config.groq_model,
                    groq_api_key=self.config.groq_api_key,
                    temperature=0.25,
                )
            except Exception:
                return None
        return None
