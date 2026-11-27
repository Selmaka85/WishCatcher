"""
Recalculează scorul după ce frecvența și piața există.
Înainte, scorul se calcula pe frecvență 1 și pe o piață care încă nu era scrisă.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional

from app.api.models import WishData
from app.wishcatcher.analyzer.market_research_validator import MarketResearchValidator
from app.wishcatcher.prioritizer.smart_prioritizer import SmartPrioritizer
from app.wishcatcher.scorer.business_scorer import BusinessScorer
from app.wishcatcher.text_similarity import jaccard, tokens


def read_recent_intents(path: Path, limit: int = 2000) -> List[str]:
    """Citește doar intențiile deja salvate. Nu reîncarcă modelele complete."""
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(data, list):
        return []
    intents = []
    for item in data[-limit:]:
        if isinstance(item, dict) and item.get("intent"):
            intents.append(str(item["intent"]))
    return intents


def feasibility_inputs(wish: WishData) -> Dict[str, str]:
    """Intrările pe care formula de fezabilitate chiar le citește."""
    domain = wish.domain or "other"
    if domain in ("software", "finance", "education"):
        tech, cost, time = "high", "medium", "2-3 months"
    elif domain in ("logistics", "real_estate"):
        tech, cost, time = "medium", "high", "3-6 months"
    else:
        tech, cost, time = "medium", "medium", "3-6 months"
    if len(wish.technologies or []) > 4:
        time = "3-6 months"
    return {"tech": tech, "cost": cost, "time": time}


def _same_wish(left: WishData, right_tokens: set, right_entity: str) -> bool:
    left_tokens = tokens(left.intent)
    if jaccard(left_tokens, right_tokens) >= 0.45:
        return True
    left_entity = ""
    if isinstance(left.precise_context, dict):
        left_entity = str(left.precise_context.get("entity_name") or "").strip().lower()
    return bool(left_entity) and left_entity == right_entity


def rescore_wishes(
    wishes: List[WishData],
    stored_intents: Optional[List[str]] = None,
) -> List[WishData]:
    """Pune frecvența reală, apoi piața, apoi scorul, apoi prioritatea."""
    if not wishes:
        return []
    stored = stored_intents or []
    stored_tokens = [tokens(intent) for intent in stored]
    scorer = BusinessScorer()
    prioritizer = SmartPrioritizer()
    validator = MarketResearchValidator()
    updated: List[WishData] = []

    for index, wish in enumerate(wishes):
        entity = ""
        if isinstance(wish.precise_context, dict):
            entity = str(wish.precise_context.get("entity_name") or "").strip().lower()
        frequency = 1
        for other_index, other in enumerate(wishes):
            if other_index == index:
                continue
            other_entity = ""
            if isinstance(other.precise_context, dict):
                other_entity = str(other.precise_context.get("entity_name") or "").strip().lower()
            if _same_wish(wish, tokens(other.intent), other_entity):
                frequency += 1
        for stored_set in stored_tokens:
            if _same_wish(wish, stored_set, ""):
                frequency += 1

        trigger = wish.trigger_analysis.model_dump() if wish.trigger_analysis else {}
        wish_data = {
            "intent": wish.intent,
            "frequency": frequency,
            "trigger_analysis": trigger,
            "domain": wish.domain,
            "technologies": wish.technologies or [],
            "language": wish.language,
        }
        market = scorer.get_market_analysis(wish_data)
        monetization = scorer.get_monetization_analysis(wish_data)
        wish_data["market_analysis"] = market
        wish_data["monetization"] = monetization
        wish_data["feasibility"] = feasibility_inputs(wish)
        business_score = scorer.calculate_business_score(wish_data)
        feasibility = scorer.get_feasibility(wish_data)
        wish_data["business_score"] = business_score
        priority = prioritizer.prioritize(wish_data)
        country = "RO" if wish.language == "ro" else "UK"
        validation = validator.validate_wish(wish.intent, wish.language or "en", country)
        updated.append(wish.model_copy(update={
            "frequency": frequency,
            "business_score": business_score,
            "feasibility": feasibility.value,
            "market_analysis": market,
            "monetization": monetization,
            "priority_score": priority.get("priority_score"),
            "urgency": priority.get("urgency"),
            "timing": priority.get("timing"),
            "market_readiness": priority.get("market_readiness"),
            "market_validation": validation,
        }))
    return updated
