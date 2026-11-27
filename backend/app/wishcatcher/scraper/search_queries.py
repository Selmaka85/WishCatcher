"""
Fraze de căutare pentru nevoi nespuse direct.
Lista nu mai e blocată în spatele combinației România + română.
"""

from typing import Dict, List, Optional

from app.wishcatcher.text_similarity import looks_romanian

# Parafraze, nu doar „mi-aș dori” / „i wish”.
RO_WISH_QUERIES = [
    "de ce nu există",
    "nu se găsește nicăieri",
    "ar trebui să existe",
    "există vreo aplicație",
    "ce program folosiți pentru",
    "alternativă la",
    "m-am săturat să fac manual",
    "fac asta în excel",
    "workaround pentru",
    "nu merge deloc",
    "prea scump pentru ce face",
    "recomandați un soft",
    "aplicație care să",
    "cum automatizez",
    "lipsește funcția",
    "încă nu avem",
    "cine cunoaște un serviciu",
    "eroare e-factura",
    "soluție pentru",
    "nu găsesc pe emag",
]

EN_WISH_QUERIES = [
    "i wish there was",
    "why isn't there an app",
    "looking for a tool that",
    "is there an app for",
    "nothing does this",
    "tired of doing this manually",
    "workaround for",
    "alternative to",
    "too expensive for what it does",
    "doesn't exist yet",
    "anyone built a tool",
    "how do you automate",
    "missing feature",
    "recommend a tool for",
    "still no good solution",
    "does anyone know a service",
    "stuck doing this in excel",
    "why is there no",
]


def _unique(items: List[str]) -> List[str]:
    seen = set()
    unique_items = []
    for item in items:
        cleaned = " ".join(item.split())
        if len(cleaned) < 3:
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        unique_items.append(cleaned)
    return unique_items


def build_search_plan(
    filters: Optional[Dict] = None,
    per_language: int = 4,
) -> Dict[str, List[str]]:
    """
    Alege frazele care chiar se caută.

    Limba decide lista. Geografia nu mai stinge căutarea:
    „global” + „toate limbile” primește și română, și engleză.
    """
    filters = filters or {}
    language = str(filters.get("language") or "all").lower()
    extra = filters.get("extra_queries") or []
    extra_queries = [query.strip() for query in extra if isinstance(query, str) and query.strip()]

    # Limba cerută de utilizator decide lista. Geografia nu o stinge.
    want_ro = language in ("ro", "all")
    want_en = language in ("en", "all")

    if want_ro and want_en:
        romanian_extra = [query for query in extra_queries if looks_romanian(query)]
        english_extra = [query for query in extra_queries if not looks_romanian(query)]
    elif want_ro:
        romanian_extra = extra_queries
        english_extra = []
    else:
        romanian_extra = []
        english_extra = extra_queries

    romanian = _unique(romanian_extra + RO_WISH_QUERIES)[:per_language] if want_ro else []
    english = _unique(english_extra + EN_WISH_QUERIES)[:per_language] if want_en else []
    return {"ro": romanian, "en": english}
