"""Minimal OpenAI-compatible chat-completions client with structured output.

When no API key is configured (FM_LLM_API_KEY empty) `available` is False and
callers must fall back to the deterministic rule engine.
"""
from __future__ import annotations

import json
import logging

import httpx
from pydantic import BaseModel

from app.config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self) -> None:
        self.base_url = settings.llm_base_url.rstrip("/")
        self.api_key = settings.llm_api_key
        self.model = settings.llm_model
        self.timeout = settings.llm_timeout_s

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def structured(self, schema: type[BaseModel], system: str, user: str, temperature: float = 0.0) -> BaseModel | None:
        """One structured-output call. Returns parsed model or None on failure."""
        if not self.available:
            return None
        payload = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "strict": True,
                    "schema": _json_schema(schema),
                },
            },
        }
        try:
            resp = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return schema.model_validate_json(content)
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM structured call failed: %s", exc)
            return None


def _json_schema(model: type[BaseModel]) -> dict:
    """Draft-2020-12 schema with all fields required (strict mode)."""
    schema = model.model_json_schema()
    schema = _strictify(schema, defs=schema.get("$defs", {}))
    return schema


def _strictify(node: dict, defs: dict) -> dict:
    if isinstance(node, dict):
        if "anyOf" in node:
            return node
        props = node.get("properties")
        if props is not None and node.get("type") == "object":
            node["additionalProperties"] = False
            node["required"] = list(props.keys())
            for v in props.values():
                _strictify(v, defs)
        for key in ("items",):
            if key in node:
                _strictify(node[key], defs)
    return node


_client: LLMClient | None = None


def get_llm() -> LLMClient:
    global _client
    if _client is None:
        _client = LLMClient()
    return _client


def dumps(obj: BaseModel) -> str:
    return json.dumps(obj.model_dump(), ensure_ascii=False)
