"""Configuration loaded from environment variables."""
from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel


class Settings(BaseModel):
    # LLM (OpenAI-compatible). When api_key is empty the pipeline falls back
    # to the deterministic rule engine for every semantic task.
    llm_base_url: str = os.getenv("FM_LLM_BASE_URL", "https://api.openai.com/v1")
    llm_api_key: str = os.getenv("FM_LLM_API_KEY", "")
    llm_model: str = os.getenv("FM_LLM_MODEL", "gpt-4o-mini")
    llm_timeout_s: float = float(os.getenv("FM_LLM_TIMEOUT_S", "120"))

    # Output directory for parsed IR / graph JSON.
    output_dir: Path = Path(os.getenv("FM_OUTPUT_DIR", "out"))


settings = Settings()
