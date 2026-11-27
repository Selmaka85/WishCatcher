"""
Verifică rupturile care schimbau rezultatul:
căutarea oarbă, citatul inventat, scorul pe frecvență 1, validarea fără dovezi,
wish-ul combinat din text fals și pierderea contextului la salvare.
"""

import os
import tempfile
from datetime import datetime

os.environ["LLM_ENABLED"] = "false"

from app.api.models import TriggerAnalysis, WishData
from app.llm.business_plan import merge_plan
from app.llm.client import extract_json, normalize_base_url, quote_in_source
from app.storage.wish_storage import WishStorage
from app.wishcatcher.analyzer.market_research_validator import MarketResearchValidator
from app.wishcatcher.clusterer.complementarity_detector import ComplementarityDetector
from app.wishcatcher.scorer.rescore import rescore_wishes
from app.wishcatcher.scraper.search_queries import build_search_plan


def _wish(intent: str, wish_id: str, entity: str = "factura electronica") -> WishData:
    return WishData(
        id=wish_id,
        intent=intent,
        domain="software",
        score=0.8,
        business_score=0.2,
        feasibility="medium",
        source="reddit",
        timestamp=datetime.now(),
        language="ro",
        interpretation_mode="llm",
        evidence_quote="nu exista o aplicatie pentru factura",
        precise_context={
            "entity_type": "software",
            "entity_name": entity,
            "specificity_score": 0.8,
        },
        trigger_analysis=TriggerAnalysis(emotional_intensity=0.5),
    )


def test_default_search_includes_both_languages_and_synonyms():
    from datetime import datetime
    moment = datetime(2026, 1, 1)
    plan = build_search_plan({"geography": {"level": "global"}, "language": "all"}, when=moment)
    from app.wishcatcher.scraper.search_queries import current_theme
    theme = current_theme(moment)
    assert plan["theme"] == theme["id"]
    assert theme["ro"][0] in plan["ro"]
    assert theme["en"][0] in plan["en"]
    romanian_only = build_search_plan({"geography": {"level": "global"}, "language": "ro"}, when=moment)
    assert romanian_only["en"] == []
    assert romanian_only["ro"]


def test_quote_must_come_from_the_post():
    source = "M-am săturat să fac factura manual în fiecare lună."
    assert quote_in_source("să fac factura manual", source)
    assert quote_in_source("să   fac\nfactura manual", source)
    assert not quote_in_source("vreau o rachetă spre soare", source)
    assert not quote_in_source("scurt", source)


def test_json_fence_is_removed():
    parsed = extract_json('```json\n{"ro": ["ce lipsește"]}\n```')
    assert parsed["ro"] == ["ce lipsește"]


def test_base_url_gains_v1_only_at_the_root():
    assert normalize_base_url("http://127.0.0.1:11434") == "http://127.0.0.1:11434/v1"
    assert normalize_base_url("https://api.openai.com/v1") == "https://api.openai.com/v1"


def test_repeated_wish_outranks_a_single_one():
    repeated = _wish("aplicatie pentru factura electronica", "a")
    twin = _wish("aplicatie pentru factura electronica in romania", "b")
    other = _wish("bicicleta electrica pliabila de oras", "c", entity="bicicleta electrica")
    scored = {wish.id: wish for wish in rescore_wishes([repeated, twin, other])}
    assert scored["a"].frequency >= 2
    assert scored["c"].frequency == 1
    assert scored["a"].market_analysis["market_size"] == "medium"
    assert scored["c"].market_analysis["market_size"] == "small"
    assert scored["a"].business_score > scored["c"].business_score


def test_empty_market_evidence_is_not_a_validation():
    result = MarketResearchValidator().validate_wish("o aplicatie de facturi", "ro", "RO")
    assert result["is_valid"] is False
    assert result["confidence"] == 0.0
    assert result["evidence"]["status"] == "unconfigured"


def test_saved_precise_context_survives_reload():
    with tempfile.TemporaryDirectory() as directory:
        storage = WishStorage(directory)
        original = _wish("aplicatie pentru factura electronica", "wish_saved")
        storage.save_wishes([original])
        loaded = storage.get_wish("wish_saved")
        assert loaded is not None
        assert loaded.language == "ro"
        assert loaded.precise_context["entity_name"] == "factura electronica"
        assert loaded.interpretation_mode == "llm"


def test_combine_loads_real_wishes_and_matches_the_response_contract():
    with tempfile.TemporaryDirectory() as directory:
        storage = WishStorage(directory)
        storage.save_wishes([
            _wish("aplicatie pentru factura electronica", "wish_one"),
            _wish("aplicatie pentru factura electronica pentru firme", "wish_two"),
        ])
        detector = ComplementarityDetector()
        loaded = detector._load_wishes(["wish_one", "wish_two"], storage)
        assert loaded[0]["intent"] != "Intent for wish_one"
        try:
            detector._load_wishes(["wish_missing"], storage)
            raise AssertionError("id-ul lipsă trebuia să oprească combinarea")
        except ValueError as exc:
            assert "wish_missing" in str(exc)


def test_plan_merge_keeps_the_fields_the_screen_reads():
    template = {
        "executive_summary": {"idea": "Facturi", "value_proposition": "Scapi de excel"},
        "market_analysis": {"target_market": {"size": "small", "demographic": "firme", "geographic": "România"}},
        "product_description": {"name": "Facturi"},
        "business_model": {"revenue_streams": [{"type": "subscription", "pricing": "ipoteză"}]},
        "go_to_market": {"marketing_channels": ["SEO"]},
        "financial_projections": {"year_1": {"revenue": "ipoteză"}},
        "implementation_plan": {"timeline": "2-3 months"},
    }
    broken = {"market_analysis": {"note": "fără formă"}, "business_model": {"revenue_streams": ["abonament"]}}
    merged = merge_plan(template, broken)
    assert merged["market_analysis"]["target_market"]["size"] == "small"
    assert merged["business_model"]["revenue_streams"][0]["type"] == "subscription"
    assert merged["executive_summary"]["generation_mode"] == "llm"
    assert "ipotez" in merged["executive_summary"]["numbers_are"]


def test_article_text_skips_the_menu():
    from app.wishcatcher.scraper.idea_sources import extract_article_text
    html = """
    <nav>Acasa Forum Login Contul meu</nav>
    <article><p>Nu gasesc un program care sa emita factura finala dupa un avans la alt curs valutar.</p></article>
    <footer>Toate drepturile rezervate</footer>
    """
    text = extract_article_text(html)
    assert "factura finala" in text
    assert "Login" not in text


def test_second_quote_is_kept_only_when_it_is_in_the_post():
    from app.llm.pipeline import apply_quote_fixes

    class Post:
        post_title = "Factura"
        post_text = "Nu gasesc un program care sa emita factura finala dupa un avans."
        comments = []

    post = Post()
    misses = [{
        "post_index": 0,
        "wish_index": 0,
        "raw": {"quote": "vreau o racheta", "intent_short": "program de facturi"},
        "context": post,
    }]
    good = apply_quote_fixes(misses, [{"post_index": 0, "wish_index": 0, "quote": "program care sa emita factura finala"}])
    bad = apply_quote_fixes(misses, [{"post_index": 0, "wish_index": 0, "quote": "inventat de model"}])
    assert good[0][0]["quote"] == "program care sa emita factura finala"
    assert bad == []


def test_idea_sources_keep_a_real_request_and_drop_a_crisis():
    from app.wishcatcher.scraper.idea_sources import IDEA_PAGES, REGISTERED_SOURCES, extract_threads

    html = """
    <a href="/forum/9/123/factura-finala-dupa-avans.html">Cum emit factura finală după o factură de avans la alt curs</a>
    <a href="/forum/20/99/divort-si-pensie.html">Vreau divorț și pensie alimentară pentru copil</a>
    <a href="/forum/9/124/x.html">Login</a>
    """
    found = extract_threads(html, "https://www.avocatnet.ro/", r"/forum/.+/\d+/", 10)
    titles = [title for title, _url in found]
    assert any("factură" in title or "factura" in title.lower() for title in titles)
    assert all("divor" not in title.lower() for title in titles)
    assert all(len(title) >= 24 for title in titles)
    for name in ("avocatnet", "olx", "consumeractiongroup", "bogleheads", "houzz"):
        assert name in IDEA_PAGES
        assert name in REGISTERED_SOURCES
    assert "github" in REGISTERED_SOURCES
    assert "stackexchange" in REGISTERED_SOURCES


if __name__ == "__main__":
    tests = [value for name, value in globals().items() if name.startswith("test_")]
    failed = 0
    for test in tests:
        try:
            test()
            print(f"ok {test.__name__}")
        except Exception as exc:
            failed += 1
            print(f"FAIL {test.__name__}: {exc}")
    if failed:
        raise SystemExit(failed)
    print(f"{len(tests)} teste au trecut")
