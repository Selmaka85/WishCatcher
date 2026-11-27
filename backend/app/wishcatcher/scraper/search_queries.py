"""
Fraze de căutare pentru nevoi nespuse direct.
În fiecare zi una dintre meserii stă în față. Lista generală umple ce rămâne.
"""

from datetime import datetime
from typing import Dict, List, Optional

from app.wishcatcher.text_similarity import looks_romanian

# O temă pe zi, ca să nu căutăm mereu aceleași „nu există”.
THEMES = [
    {
        "id": "fiscal",
        "label": "facturi și fisc",
        "ro": [
            "eroare e-factura",
            "program facturare care să",
            "declarație unică nu pot",
            "închid luna în excel",
        ],
        "en": [
            "invoice software missing",
            "bookkeeping still in excel",
            "vat return takes all day",
            "need a tool for receipts",
        ],
    },
    {
        "id": "housing",
        "label": "chirie și locuință",
        "ro": [
            "depozit chirie nereturnat",
            "nu găsesc meseriaș serios",
            "contract închiriere model",
            "probleme cu asociația de proprietari",
        ],
        "en": [
            "landlord kept my deposit",
            "looking for a reliable tradesman",
            "tenancy agreement problem",
            "can't find a rental",
        ],
    },
    {
        "id": "childcare",
        "label": "creșă și îngrijire",
        "ro": [
            "caut creșă în zonă",
            "nu găsesc bonă",
            "afterschool prea scump",
            "listă de așteptare grădiniță",
        ],
        "en": [
            "can't find a nursery place",
            "looking for a childminder",
            "after school club full",
            "childcare costs too much",
        ],
    },
    {
        "id": "trades",
        "label": "meseriași și service",
        "ro": [
            "caut instalator serios",
            "service auto care nu",
            "piesă care nu se găsește",
            "deviz mult prea mare",
        ],
        "en": [
            "mechanic overcharged me",
            "can't find the part",
            "quote way too high",
            "looking for a decent plumber",
        ],
    },
    {
        "id": "local",
        "label": "servicii locale",
        "ro": [
            "nu răspunde nimeni la programare",
            "caut contabil pentru pfa",
            "firmă care nu vine",
            "recomandare fără țepe",
        ],
        "en": [
            "nobody answers the booking",
            "looking for an accountant",
            "contractor never showed up",
            "need a local service that",
        ],
    },
    {
        "id": "software",
        "label": "software care lipsește",
        "ro": [
            "există vreo aplicație care să",
            "lipsește funcția de export",
            "alternativa românească la",
            "fac asta manual în fiecare zi",
        ],
        "en": [
            "is there an app that",
            "missing export feature",
            "alternative to that doesn't",
            "still doing this manually",
        ],
    },
]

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


def current_theme(when: Optional[datetime] = None) -> Dict[str, object]:
    """Tema se schimbă o dată pe zi, la fel pentru toată colectarea."""
    moment = when or datetime.now()
    return THEMES[moment.toordinal() % len(THEMES)]


def build_search_plan(
    filters: Optional[Dict] = None,
    per_language: int = 4,
    when: Optional[datetime] = None,
) -> Dict[str, object]:
    """
    Alege frazele care chiar se caută.

    Limba decide lista. Tema zilei intră înaintea frazei generale.
    """
    filters = filters or {}
    language = str(filters.get("language") or "all").lower()
    theme = current_theme(when)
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

    # Două fraze de la model, apoi tema zilei, apoi banca generală.
    romanian = _unique(romanian_extra[:2] + list(theme["ro"]) + RO_WISH_QUERIES)[:per_language] if want_ro else []
    english = _unique(english_extra[:2] + list(theme["en"]) + EN_WISH_QUERIES)[:per_language] if want_en else []
    return {"ro": romanian, "en": english, "theme": theme["id"], "theme_label": theme["label"]}
