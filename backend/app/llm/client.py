"""
Client unic pentru Ollama, LM Studio, vLLM, OpenAI, Groq sau OpenRouter.
Toate vorbesc același endpoint /v1/chat/completions.
"""

import json
import os
import re
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import httpx


def normalize_base_url(url: str) -> str:
    """Păstrează un URL care are deja cale. Adaugă /v1 doar la rădăcină."""
    cleaned = url.strip().rstrip("/")
    if not cleaned:
        return ""
    path = urlparse(cleaned).path
    if path in ("", "/"):
        return cleaned + "/v1"
    return cleaned


def extract_json(content: str) -> Dict[str, Any]:
    """Scoate obiectul JSON dintr-un răspuns, inclusiv dintr-un bloc markdown."""
    if not content or not content.strip():
        raise ValueError("Răspunsul modelului este gol")
    text = content.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            text = text[start:end + 1]
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("Răspunsul modelului nu este un obiect JSON")
    return parsed


def quote_in_source(quote: str, source: str) -> bool:
    """
    Citatul trebuie să fie o bucată reală din postare.
    Altfel modelul a inventat dorința.
    """
    if not quote or not source:
        return False

    def normalize(value: str) -> str:
        return re.sub(r"\s+", " ", value).strip().lower()

    normalized_quote = normalize(quote)
    if len(normalized_quote) < 12:
        return False
    return normalized_quote in normalize(source)


class LLMClient:
    """Un singur client. Adresa, cheia și modelul vin din mediu."""

    def __init__(self) -> None:
        self.base_url = ""
        self.api_key = ""
        self.model = ""
        self.timeout = 60.0
        self._probed = False
        self._available = False
        self.last_error: Optional[str] = None
        self._refresh_config()

    def _refresh_config(self) -> None:
        self.enabled_flag = os.getenv("LLM_ENABLED", "auto").strip().lower()
        configured = os.getenv("LLM_BASE_URL", "").strip()
        self.base_url = normalize_base_url(configured) if configured else ""
        self.api_key = os.getenv("LLM_API_KEY", "").strip()
        self.model = os.getenv("LLM_MODEL", "").strip()
        try:
            self.timeout = float(os.getenv("LLM_TIMEOUT", "60"))
        except ValueError:
            self.timeout = 60.0

    def _disabled(self) -> bool:
        return self.enabled_flag in ("0", "false", "no", "off")

    def public_status(self) -> Dict[str, Any]:
        """Stare fără secrete. Nu deschide rețeaua."""
        return {
            "enabled_flag": self.enabled_flag,
            "base_url": self.base_url or None,
            "model": self.model or None,
            "reachable": self._available if self._probed else None,
            "detail": self.last_error,
        }

    async def ensure(self) -> bool:
        """
        Verifică o dată dacă modelul răspunde.
        auto încearcă Ollama pe 127.0.0.1:11434 când nu există o adresă.
        """
        self._refresh_config()
        if self._disabled():
            self._probed = True
            self._available = False
            self.last_error = (
                "LLM_ENABLED este oprit. Pune auto sau true, apoi pornește Ollama "
                "sau setează LLM_BASE_URL către un API compatibil OpenAI."
            )
            return False
        if self._probed:
            return self._available

        if not self.base_url:
            self.base_url = "http://127.0.0.1:11434/v1"

        self._probed = True
        headers = self._headers()
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                response = await client.get(f"{self.base_url}/models", headers=headers)
            if response.status_code >= 500:
                self._available = False
                self.last_error = f"Modelul a răspuns {response.status_code} la {self.base_url}/models"
                return False
            if response.status_code in (401, 403):
                self._available = False
                self.last_error = "Cheia API a fost refuzată. Verifică LLM_API_KEY."
                return False
            self._available = response.status_code < 400
            if response.status_code == 200 and not self.model:
                self.model = self._pick_model(response.json())
            if not self.model:
                host = urlparse(self.base_url).netloc
                self.model = "gpt-4o-mini" if "openai.com" in host else "llama3.1"
            if not self._available:
                self.last_error = f"Nu pot folosi modelul la {self.base_url} (HTTP {response.status_code})"
            else:
                self.last_error = None
            return self._available
        except Exception as exc:
            self._available = False
            self.last_error = f"Modelul nu răspunde la {self.base_url}: {exc}"
            return False

    def _pick_model(self, payload: Any) -> str:
        host = urlparse(self.base_url).netloc
        if "openai.com" in host:
            return "gpt-4o-mini"
        models = payload.get("data") if isinstance(payload, dict) else None
        if isinstance(models, list) and models:
            first = models[0]
            if isinstance(first, dict) and first.get("id"):
                return str(first["id"])
        return ""

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def complete_json(self, system: str, user: str) -> Dict[str, Any]:
        """Cere un obiect JSON. Reîncearcă o dată fără response_format, pentru serverele locale."""
        if not await self.ensure():
            raise RuntimeError(self.last_error or "Modelul nu este disponibil")
        try:
            return await self._post_json(system, user, force_json=True)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in (400, 422):
                raise
            return await self._post_json(system, user, force_json=False)

    async def _post_json(self, system: str, user: str, force_json: bool) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": self.model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if force_json:
            payload["response_format"] = {"type": "json_object"}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=self._headers(),
            )
            response.raise_for_status()
            body = response.json()
        content = body["choices"][0]["message"]["content"]
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in content
            )
        return extract_json(str(content))


_CLIENT: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """Aceeași instanță pe proces. Configurația se recitește la ensure()."""
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = LLMClient()
    return _CLIENT
