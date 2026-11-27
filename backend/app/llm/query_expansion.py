"""O singură chemare care lărgește frazele de căutare cu sinonimele modelului."""

from typing import Dict, List

from app.llm.client import LLMClient
from app.llm.prompts import QUERY_SYSTEM
from app.wishcatcher.scraper.search_queries import current_theme


async def expand_search_queries(client: LLMClient, filters: Dict) -> List[str]:
    """Întoarce fraze scurte din tema zilei. Lista goală când modelul nu dă JSON utilizabil."""
    geography = (filters or {}).get("geography") or {}
    geo = geography.get("level") or "global"
    language = (filters or {}).get("language") or "all"
    theme = current_theme()
    user = (
        f"Tema zilei: {theme['label']}. Geografie: {geo}. Filtru de limbă: {language}. "
        "Scrie doar fraze din tema asta, cu sinonimele ei."
    )
    payload = await client.complete_json(QUERY_SYSTEM, user)
    phrases: List[str] = []
    for key in ("ro", "en"):
        values = payload.get(key) or []
        if not isinstance(values, list):
            continue
        for value in values:
            if isinstance(value, str):
                cleaned = " ".join(value.split())
                if 2 <= len(cleaned.split()) <= 8:
                    phrases.append(cleaned)
    # Păstrează ordinea și taie duplicatele.
    seen = set()
    unique: List[str] = []
    for phrase in phrases:
        marker = phrase.lower()
        if marker in seen:
            continue
        seen.add(marker)
        unique.append(phrase)
    return unique[:12]
