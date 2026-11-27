"""
Transformă postările în wish-uri prin model.
O dorință rămâne doar dacă citatul ei există în textul sursă.
"""

import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from app.api.models import TriggerAnalysis, WishData
from app.llm.client import LLMClient, quote_in_source
from app.llm.prompts import QUOTE_RETRY_SYSTEM, WISH_SYSTEM

_DOMAINS = {"software", "education", "health", "finance", "real_estate", "logistics", "other"}
_ENTITIES = {"product", "software", "service", "other"}


def _source_text(context: Any) -> str:
    title = getattr(context, "post_title", "") or ""
    body = getattr(context, "post_text", "") or ""
    comments = getattr(context, "comments", None) or []
    comment_text = []
    for comment in comments[:8]:
        if isinstance(comment, dict):
            comment_text.append(str(comment.get("body") or comment.get("text") or ""))
        else:
            comment_text.append(str(comment))
    return "\n".join(part for part in [title, body, "\n".join(comment_text)] if part)


def _clip(value: str, limit: int) -> str:
    text = value or ""
    if len(text) <= limit:
        return text
    return text[:limit]


def _as_float(value: Any, default: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(1.0, number))


def _wish_from_item(
    raw: Dict[str, Any],
    context: Any,
    index: int,
) -> Optional[WishData]:
    if not isinstance(raw, dict) or raw.get("absurd") is True:
        return None
    source_text = _source_text(context)
    quote = str(raw.get("quote") or "").strip()
    if not quote_in_source(quote, source_text):
        return None
    specificity = _as_float(raw.get("specificity"), 0.0)
    if specificity < 0.45:
        return None
    intent = " ".join(str(raw.get("intent_short") or "").split())
    if len(intent) < 8:
        return None

    language = str(raw.get("language") or "en").lower()
    if language not in ("ro", "en"):
        language = "ro" if any(char in source_text for char in "ăâîșțĂÂÎȘȚ") else "en"
    domain = str(raw.get("domain") or "other").lower()
    if domain not in _DOMAINS:
        domain = "other"
    entity_type = str(raw.get("entity_type") or "other").lower()
    if entity_type not in _ENTITIES:
        entity_type = "other"

    pain_points = []
    for pain in raw.get("pain_points") or []:
        if isinstance(pain, str) and pain.strip():
            pain_points.append({"text": pain.strip(), "severity": "high", "type": "effort"})
    problem = " ".join(str(raw.get("problem") or "").split())
    emotional = _as_float(raw.get("emotional_intensity"), 0.4)
    technologies = [str(item) for item in (raw.get("technologies") or []) if str(item).strip()][:8]
    metadata = getattr(context, "metadata", None) or {}
    timestamp = getattr(context, "post_timestamp", None)
    when = datetime.fromtimestamp(timestamp) if isinstance(timestamp, (int, float)) and timestamp > 0 else datetime.now()

    structured = {
        "what": str(raw.get("entity_name") or intent),
        "why": str(raw.get("why") or problem),
        "who": str(raw.get("who") or ""),
        "problem": problem,
        "how": str(raw.get("intent_full") or intent),
        "key_features": technologies,
        "pain_points": [point["text"] for point in pain_points],
    }
    precise = {
        "entity_type": entity_type,
        "entity_name": str(raw.get("entity_name") or "").strip(),
        "category": domain,
        "functionality": problem,
        "specificity_score": specificity,
        "relevance_score": specificity,
    }
    return WishData(
        id=f"wish_{getattr(context, 'post_id', index)}_{index}_{when.timestamp()}",
        intent=intent,
        intent_full=" ".join(str(raw.get("intent_full") or intent).split()),
        structured=structured,
        domain=domain,
        score=specificity,
        business_score=0.0,
        technologies=technologies,
        feasibility="medium",
        trigger_analysis=TriggerAnalysis(
            trigger={"text": problem or quote, "type": "llm"},
            frustration={"expressions": [point["text"] for point in pain_points[:3]]} if pain_points else None,
            pain_points=pain_points,
            emotional_intensity=emotional,
        ),
        source=str(metadata.get("source") or "unknown"),
        source_url=metadata.get("url"),
        timestamp=when,
        frequency=1,
        language=language,
        interpretation_mode="llm",
        evidence_quote=quote,
        precise_context=precise,
    )


async def wishes_from_contexts(
    contexts: List[Any],
    filters: Dict[str, Any],
    client: LLMClient,
) -> Tuple[List[WishData], Dict[str, Any], List[Any]]:
    """
    Întoarce wish-urile acceptate, meta și contextele al căror lot a eșuat.
    Un lot eșuat poate cădea pe reguli. Un lot reușit fără dorință nu cade pe reguli.
    """
    try:
        cap = int(os.getenv("LLM_MAX_POSTS", "24"))
    except ValueError:
        cap = 24
    try:
        batch_size = int(os.getenv("LLM_BATCH_SIZE", "3"))
    except ValueError:
        batch_size = 3
    batch_size = max(1, min(batch_size, 6))
    selected = list(contexts[: max(cap, 0)])
    skipped = list(contexts[len(selected):])
    wishes: List[WishData] = []
    failed: List[Any] = []
    dropped_unquoted = 0
    interpreted = 0

    for start in range(0, len(selected), batch_size):
        batch = selected[start:start + batch_size]
        blocks = []
        for offset, context in enumerate(batch):
            blocks.append(
                f"POST {offset}\n"
                f"TITLE: {_clip(getattr(context, 'post_title', '') or '', 200)}\n"
                f"TEXT: {_clip(getattr(context, 'post_text', '') or '', 2200)}"
            )
        try:
            payload = await client.complete_json(WISH_SYSTEM, "\n\n".join(blocks))
        except Exception as exc:
            print(f"[LLM] Lotul {start} a eșuat: {exc}")
            failed.extend(batch)
            continue

        items = payload.get("items") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            failed.extend(batch)
            continue
        interpreted += len(batch)
        by_index = {}
        for item in items:
            if isinstance(item, dict) and isinstance(item.get("post_index"), int):
                by_index[item["post_index"]] = item.get("wishes") or []
        misses = []
        for offset, context in enumerate(batch):
            for wish_index, raw in enumerate(by_index.get(offset, [])):
                if not isinstance(raw, dict) or raw.get("absurd") is True:
                    continue
                if quote_in_source(str(raw.get("quote") or ""), _source_text(context)):
                    _append_wish(wishes, raw, context, filters)
                    continue
                misses.append({"post_index": offset, "wish_index": wish_index, "raw": raw, "context": context})
        if misses:
            recovered = await _retry_quotes(client, batch, misses)
            dropped_unquoted += len(misses) - len(recovered)
            for raw, context in recovered:
                _append_wish(wishes, raw, context, filters)

    language = (filters or {}).get("language") or "all"
    detail = "Modelul a citit postările și a păstrat doar dorințele cu citat în text."
    if failed:
        detail = "O parte din postări nu au putut fi citite de model și cad pe reguli."
    if skipped:
        detail += f" {len(skipped)} postări au rămas necitite din cauza limitei LLM_MAX_POSTS."
    if dropped_unquoted:
        detail += f" {dropped_unquoted} propuneri au fost aruncate pentru că citatul nu era în text."
    mode = "llm"
    if failed and wishes:
        mode = "mixed"
    elif failed and not wishes:
        mode = "rules_fallback"
    meta = {
        "mode": mode,
        "model": client.model,
        "base_url": client.base_url,
        "contexts": len(contexts),
        "interpreted": interpreted,
        "dropped_unquoted": dropped_unquoted,
        "skipped": len(skipped),
        "language_filter": language,
        "detail": detail,
    }
    # Postările peste capacitate nu intră în reguli: regulile produc text lipit.
    return wishes, meta, failed


def _append_wish(wishes: List[WishData], raw: Dict[str, Any], context: Any, filters: Dict[str, Any]) -> None:
    wish = _wish_from_item(raw, context, len(wishes))
    if wish is None or not _passes_filters(wish, filters):
        return
    wishes.append(wish)


def apply_quote_fixes(
    misses: List[Dict[str, Any]],
    fixes: List[Dict[str, Any]],
) -> List[Tuple[Dict[str, Any], Any]]:
    """Păstrează doar citatele care se găsesc acum în textul postării."""
    by_key = {}
    for fix in fixes or []:
        if not isinstance(fix, dict):
            continue
        by_key[(fix.get("post_index"), fix.get("wish_index"))] = str(fix.get("quote") or "").strip()
    recovered = []
    for miss in misses:
        quote = by_key.get((miss["post_index"], miss["wish_index"]), "")
        if not quote_in_source(quote, _source_text(miss["context"])):
            continue
        raw = dict(miss["raw"])
        raw["quote"] = quote
        recovered.append((raw, miss["context"]))
    return recovered


async def _retry_quotes(client: LLMClient, batch: List[Any], misses: List[Dict[str, Any]]):
    blocks = []
    for offset, context in enumerate(batch):
        blocks.append(
            f"POST {offset}\nTEXT: {_clip(getattr(context, 'post_text', '') or '', 2200)}"
        )
    asks = []
    for miss in misses:
        asks.append(
            f"post_index={miss['post_index']} wish_index={miss['wish_index']} "
            f"citat_gresit={str(miss['raw'].get('quote') or '')[:180]}"
        )
    try:
        payload = await client.complete_json(
            QUOTE_RETRY_SYSTEM,
            "\n\n".join(blocks) + "\n\nDE CORECTAT:\n" + "\n".join(asks),
        )
    except Exception as exc:
        print(f"[LLM] A doua copiere a citatului a eșuat: {exc}")
        return []
    fixes = payload.get("fixes") if isinstance(payload, dict) else None
    if not isinstance(fixes, list):
        return []
    return apply_quote_fixes(misses, fixes)


def _passes_filters(wish: WishData, filters: Dict[str, Any]) -> bool:
    filters = filters or {}
    language = filters.get("language") or "all"
    domain = filters.get("domain") or "all"
    if language not in (None, "", "all") and wish.language != language:
        return False
    if domain not in (None, "", "all") and wish.domain != domain:
        return False
    return True
