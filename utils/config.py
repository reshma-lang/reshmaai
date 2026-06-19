from dataclasses import dataclass
import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ModuleNotFoundError:
    pass


@dataclass(frozen=True)
class AppConfig:
    llm_provider: str = os.getenv("LLM_PROVIDER", "local").strip().lower()
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    chroma_dir: str = os.getenv("CHROMA_DIR", "chroma_store")
    max_context_chars: int = int(os.getenv("MAX_CONTEXT_CHARS", "50000"))


def get_config() -> AppConfig:
    return AppConfig()
