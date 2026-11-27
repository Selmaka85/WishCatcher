"""Client pentru un model local sau un API compatibil OpenAI."""

from app.llm.client import LLMClient, get_llm_client

__all__ = ["LLMClient", "get_llm_client"]
