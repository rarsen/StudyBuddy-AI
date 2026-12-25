
from typing import List, Union
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
import os


class Settings(BaseSettings):
    # API Configuration
    API_V1_PREFIX: str = "/api"
    PROJECT_NAME: str = "MindSpark"

    # Environment
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Database Configuration
    DATABASE_URL: str

    # Security Configuration
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # CORS Configuration
    BACKEND_CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:8000",
    ]

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    # OpenAI Configuration
    OPENAI_API_KEY: str
    # gpt-6-luna is the cheapest model ($0.10 in / $0.50 out per 1M tokens).
    # GPT-6 models reject `max_tokens` and any non-default `temperature`;
    # the output cap is sent as `max_completion_tokens` instead.
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-6-luna")
    OPENAI_MAX_TOKENS: int = int(os.getenv("OPENAI_MAX_TOKENS", "600"))
    # "none" = no hidden reasoning tokens (they are billed as output).
    # Supported: none, low, medium, high, xhigh.
    OPENAI_REASONING_EFFORT: str = os.getenv("OPENAI_REASONING_EFFORT", "none")
    # "low" = shorter answers = fewer output tokens. Supported: low, medium, high.
    OPENAI_VERBOSITY: str = os.getenv("OPENAI_VERBOSITY", "low")
    # How many previous chat messages are re-sent as context with each call.
    OPENAI_HISTORY_MESSAGES: int = int(os.getenv("OPENAI_HISTORY_MESSAGES", "6"))

    # Local / offline LLM (Ollama serving an open-weights model pulled from
    # the Hugging Face ecosystem, e.g. Qwen2.5). Ollama exposes an
    # OpenAI-compatible API, so the same SDK client is reused with a
    # different base_url — no extra dependency.
    LOCAL_LLM_BASE_URL: str = os.getenv("LOCAL_LLM_BASE_URL", "http://ollama:11434/v1")
    LOCAL_LLM_MODEL: str = os.getenv("LOCAL_LLM_MODEL", "qwen2.5:1.5b")
    LOCAL_LLM_MAX_TOKENS: int = int(os.getenv("LOCAL_LLM_MAX_TOKENS", "350"))
    # CPU-only inference is slow; give it room before giving up.
    LOCAL_LLM_TIMEOUT_S: int = int(os.getenv("LOCAL_LLM_TIMEOUT_S", "240"))
    # Fewer, shorter sources keep prompt prefill fast on a CPU.
    LOCAL_LLM_MAX_SOURCES: int = int(os.getenv("LOCAL_LLM_MAX_SOURCES", "3"))

    # Self-check quiz generation
    QUIZ_QUESTIONS: int = int(os.getenv("QUIZ_QUESTIONS", "5"))

    # Embedding Configuration (RAG)
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    EMBEDDING_DIMENSIONS: int = int(os.getenv("EMBEDDING_DIMENSIONS", "1536"))
    RAG_CHUNK_SIZE_TOKENS: int = int(os.getenv("RAG_CHUNK_SIZE_TOKENS", "400"))
    RAG_CHUNK_OVERLAP_TOKENS: int = int(os.getenv("RAG_CHUNK_OVERLAP_TOKENS", "80"))
    RAG_TOP_K: int = int(os.getenv("RAG_TOP_K", "5"))
    # Cosine similarity floor: chunks below this are treated as "no match".
    # Mock embeddings are noisier, so the threshold is lower there.
    RAG_MIN_SCORE: float = float(os.getenv("RAG_MIN_SCORE", "0.25"))
    RAG_MIN_SCORE_MOCK: float = float(os.getenv("RAG_MIN_SCORE_MOCK", "0.05"))

    # Code-execution sandbox
    CODE_EXEC_TIMEOUT_S: int = int(os.getenv("CODE_EXEC_TIMEOUT_S", "4"))
    CODE_EXEC_MEMORY_MB: int = int(os.getenv("CODE_EXEC_MEMORY_MB", "128"))

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
