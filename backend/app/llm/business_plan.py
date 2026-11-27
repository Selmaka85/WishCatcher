"""Planul de afaceri scris de model, pus peste șablon ca să nu rupă contractul API."""

from typing import Any, Dict

from app.llm.client import LLMClient
from app.llm.prompts import PLAN_SYSTEM

_SECTIONS = (
    "executive_summary",
    "market_analysis",
    "product_description",
    "business_model",
    "go_to_market",
    "financial_projections",
    "implementation_plan",
)


def merge_plan(template: Dict[str, Any], llm_plan: Any) -> Dict[str, Any]:
    """Păstrează forma cerută de interfață. Secțiunile stricate rămân din șablon."""
    merged = {key: template[key] for key in _SECTIONS}
    if isinstance(llm_plan, dict):
        for key in _SECTIONS:
            value = llm_plan.get(key)
            if isinstance(value, dict) and value:
                merged[key] = value

    summary = dict(merged["executive_summary"])
    template_summary = template["executive_summary"]
    if not summary.get("value_proposition"):
        summary["value_proposition"] = template_summary.get("value_proposition")
    if not summary.get("idea"):
        summary["idea"] = template_summary.get("idea")
    summary["generation_mode"] = "llm" if isinstance(llm_plan, dict) else "template"
    summary["numbers_are"] = summary.get("numbers_are") or "ipoteze, nu măsurători"
    merged["executive_summary"] = summary

    market = dict(merged["market_analysis"])
    if not isinstance(market.get("target_market"), dict):
        market["target_market"] = template["market_analysis"].get("target_market")
    merged["market_analysis"] = market

    business = dict(merged["business_model"])
    streams = business.get("revenue_streams")
    template_streams = template["business_model"].get("revenue_streams")
    if not isinstance(streams, list) or not streams or not isinstance(streams[0], dict) or not streams[0].get("type"):
        business["revenue_streams"] = template_streams
    merged["business_model"] = business
    return merged


async def generate_business_plan(client: LLMClient, wish_data: Dict[str, Any]) -> Dict[str, Any]:
    """Cere modelului planul. Aruncă dacă răspunsul nu e JSON."""
    quote = wish_data.get("evidence_quote") or ""
    user = (
        f"Limbă: {wish_data.get('language') or 'unknown'}\n"
        f"Domeniu: {wish_data.get('domain')}\n"
        f"Intent: {wish_data.get('intent')}\n"
        f"Intent complet: {wish_data.get('intent_full') or ''}\n"
        f"Citat din sursă: {quote}\n"
        f"Problemă: {(wish_data.get('structured') or {}).get('problem', '')}\n"
        f"Entitate: {(wish_data.get('precise_context') or {}).get('entity_name', '')}\n"
        "Scrie planul doar din dovada de mai sus."
    )
    return await client.complete_json(PLAN_SYSTEM, user)
