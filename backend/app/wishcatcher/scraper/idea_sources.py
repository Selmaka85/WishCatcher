"""
Surse publice pentru idei de business: forumuri și site-uri din România, UK și SUA.
O pagină care nu răspunde nu oprește celelalte. Crizele personale sunt sărite.
"""

import re
import ssl
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin

import aiohttp
from bs4 import BeautifulSoup


def _ssl_context():
    """Folosește magazinul certifi când Windows nu are emițătorul GitHub."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return None

USER_AGENT = "Mozilla/5.0 (compatible; WishCatcher/1.0; educational research)"
HTML_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

# Titluri care nu sunt o idee de produs sau de serviciu.
_PERSONAL_CRISIS = re.compile(
    r"divor[tț]|pensie alimentar|ordin de protec|custodie|violen[tț]|abuz sexual|"
    r"sinucid|suicid|fertil|fiv\b|avort|depresi[ei]|death threat|amenințare cu moartea",
    re.IGNORECASE,
)
_BOILERPLATE = re.compile(
    r"^(vezi |fii primul|intră în cont|activează|login|log in|sign in|reply|next|previous|welcome to the|promoted:)",
    re.IGNORECASE,
)


def extract_threads(
    html: str,
    page_url: str,
    href_pattern: str,
    limit: int,
) -> List[Tuple[str, str]]:
    """Titlul linkului este dorința. Linkurile scurte și navigația cad."""
    soup = BeautifulSoup(html or "", "html.parser")
    pattern = re.compile(href_pattern, re.IGNORECASE)
    seen = set()
    found: List[Tuple[str, str]] = []
    for anchor in soup.find_all("a", href=True):
        href = anchor.get("href") or ""
        if not pattern.search(href):
            continue
        title = " ".join(anchor.get_text(" ", strip=True).split())
        if len(title) < 24 or _BOILERPLATE.search(title) or _PERSONAL_CRISIS.search(title):
            continue
        absolute = urljoin(page_url, href)
        absolute = absolute.split("#")[0]
        if absolute in seen:
            continue
        seen.add(absolute)
        found.append((title, absolute))
        if len(found) >= limit:
            break
    return found


def extract_article_text(html: str) -> str:
    """Scoate textul postării, nu meniul și nu subsolul."""
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "form", "noscript", "aside"]):
        tag.decompose()
    node = None
    for selector in (
        "article",
        ".message-body",
        ".bbWrapper",
        ".post-content",
        ".entry-content",
        ".topic-body",
        ".p-body-content",
        "#post_message",
    ):
        candidate = soup.select_one(selector)
        if candidate and len(candidate.get_text(" ", strip=True)) > 80:
            node = candidate
            break
    if node is None:
        node = soup.body or soup
    text = " ".join(node.get_text(" ", strip=True).split())
    return text[:3500]


# OLX și cataloagele rămân la titlu: pagina nu e o discuție.
_THREAD_BODY_SOURCES = {
    "avocatnet", "desprecopii", "pcgarage", "mygarage",
    "consumeractiongroup", "legalbeagles", "pistonheads", "which",
    "bogleheads", "slickdeals", "houzz", "contractortalk",
    "biggerpockets", "wordpress",
}


def contexts_from_pairs(source: str, pairs: List[Tuple], region: str):
    from datetime import datetime
    import time
    from app.wishcatcher.scraper.context_collector import RedditContext

    contexts = []
    now = time.time()
    for index, pair in enumerate(pairs):
        title, url = pair[0], pair[1]
        body = pair[2] if len(pair) > 2 else ""
        text = title if not body or len(body) < 80 else f"{title}\n{body}"
        contexts.append(RedditContext(
            post_id=f"{source}_{index}_{int(now)}",
            post_title=title[:300],
            post_text=text[:4000],
            post_author=None,
            post_timestamp=now,
            post_upvotes=0,
            subreddit=source,
            comments=[],
            metadata={"source": source, "url": url, "region": region, "source_type": "idea_listing"},
        ))
    return contexts


# Pagini de listă, nu thread-uri de criză. Pattern-ul ține doar discuțiile.
IDEA_PAGES: Dict[str, Dict] = {
    "avocatnet": {
        "region": "ro",
        "href": r"/forum/discutie_\d+/",
        "pages": [
            "https://www.avocatnet.ro/forum/9/Contabilitate-in-general.html",
            "https://www.avocatnet.ro/forum/45/Fiscalitate-Impozit-pe-venit-CAS-CASS.html",
            "https://www.avocatnet.ro/forum/10/Societati-comerciale.html",
            "https://www.avocatnet.ro/forum/15/Dreptul-muncii.html",
            "https://www.avocatnet.ro/forum/71/Protectia-consumatorului.html",
            "https://www.avocatnet.ro/forum/70/Recuperari-de-creante.html",
        ],
    },
    "desprecopii": {
        "region": "ro",
        "href": r"/forums/topic/",
        "pages": [
            "https://comunitate.desprecopii.com/forums/forum/111-bone-si-babysittere/",
            "https://comunitate.desprecopii.com/forums/forum/85-cariera-sau-viata-de-la-8-la-17/",
            "https://comunitate.desprecopii.com/forums/forum/77-probleme-legislative/",
        ],
    },
    "olx": {
        "region": "ro",
        "href": r"/d/oferta/|/oferta/",
        "require": r"\bcaut",
        "pages": [
            "https://www.olx.ro/oferte/q-caut-instalator/",
            "https://www.olx.ro/oferte/q-caut-contabil/",
            "https://www.olx.ro/oferte/q-caut-bona/",
            "https://www.olx.ro/oferte/q-caut-program/",
        ],
    },
    "pcgarage": {
        "region": "ro",
        "href": r"/threads/|showthread|/topic/",
        "pages": ["https://forum.pcgarage.ro/"],
    },
    "mygarage": {
        "region": "ro",
        "href": r"showthread|/threads/|/topic/|viewtopic",
        "pages": ["https://www.mygarage.ro/forum/"],
    },
    "consumeractiongroup": {
        "region": "uk",
        "href": r"/topic/|/forum/",
        "pages": [
            "https://www.consumeractiongroup.co.uk/forum/",
            "https://nationalconsumerservice.co.uk/",
        ],
    },
    "legalbeagles": {
        "region": "uk",
        "href": r"/forums/forum/.+/\d{5,}-",
        "pages": [
            "https://legalbeagles.info/forums/forum/legal-forums/employment-law-issues",
            "https://legalbeagles.info/forums/forum/money-debt",
            "https://legalbeagles.info/forums/forum/legal-forums/motoring-parking",
            "https://legalbeagles.info/forums/forum/legal-forums/utilities-telecoms",
        ],
    },
    "pistonheads": {
        "region": "uk",
        "href": r"topic\.asp\?h=0",
        "pages": [
            "https://www.pistonheads.com/gassing/forum.asp?h=0&f=23",
            "https://www.pistonheads.com/gassing/forum.asp?h=0&f=10",
        ],
    },
    "which": {
        "region": "uk",
        "href": r"/discussion/|/topic/|/t5/",
        "pages": ["https://community.which.co.uk/"],
    },
    "bogleheads": {
        "region": "us",
        "href": r"viewtopic\.php",
        "pages": ["https://www.bogleheads.org/forum/viewforum.php?f=11"],
    },
    "slickdeals": {
        "region": "us",
        "href": r"/f/|/threads/|slickdeals\.net/f/",
        "pages": ["https://slickdeals.net/forums/"],
    },
    "houzz": {
        "region": "us",
        "href": r"/discussions/|forum\.houzz\.com/.+/\d+",
        "pages": ["https://forum.houzz.com/"],
    },
    "contractortalk": {
        "region": "us",
        "href": r"/threads/|showthread",
        "pages": ["https://www.contractortalk.com/"],
    },
    "biggerpockets": {
        "region": "us",
        "href": r"/forums/t/|/topics/",
        "pages": ["https://www.biggerpockets.com/forums"],
    },
    "alternativeto": {
        "region": "us",
        "href": r"/software/",
        "pages": ["https://alternativeto.net/browse/new-apps/"],
    },
    "wordpress": {
        "region": "us",
        "href": r"/support/topic/",
        "pages": ["https://wordpress.org/support/forum/requests-and-feedback/"],
    },
}

REGISTERED_SOURCES = set(IDEA_PAGES) | {"github", "stackexchange", "appstore"}


async def collect_registered_source(rate_limiter, source: str, filters: Optional[Dict], limit: int):
    limit = max(1, min(limit, 20))
    if source in IDEA_PAGES:
        return await _collect_html_source(rate_limiter, source, limit)
    if source == "github":
        return await _collect_github(rate_limiter, limit)
    if source == "stackexchange":
        return await _collect_stackexchange(rate_limiter, limit)
    if source == "appstore":
        return await _collect_appstore(rate_limiter, filters, limit)
    return []


async def _collect_html_source(rate_limiter, source: str, limit: int):
    spec = IDEA_PAGES[source]
    per_page = max(2, limit // max(len(spec["pages"]), 1))
    pairs: List[Tuple[str, str]] = []
    headers = {"User-Agent": HTML_USER_AGENT, "Accept": "text/html"}
    timeout = aiohttp.ClientTimeout(total=20)
    connector = aiohttp.TCPConnector(ssl=_ssl_context())
    async with aiohttp.ClientSession(timeout=timeout, headers=headers, connector=connector) as session:
        for page in spec["pages"]:
            if len(pairs) >= limit:
                break
            try:
                await rate_limiter.wait_if_needed()
                async with session.get(page) as response:
                    if response.status != 200:
                        print(f"[idea:{source}] {page} a răspuns {response.status}")
                        continue
                    html = await response.text(errors="ignore")
            except Exception as exc:
                print(f"[idea:{source}] {page} nu a putut fi citit: {exc}")
                continue
            found = extract_threads(html, page, spec["href"], per_page * 3)
            require = spec.get("require")
            if require:
                require_pattern = re.compile(require, re.IGNORECASE)
                found = [item for item in found if require_pattern.search(item[0])]
            pairs.extend(found[:per_page])
        unique = []
        seen = set()
        for title, url in pairs:
            if url in seen:
                continue
            seen.add(url)
            unique.append((title, url, ""))
            if len(unique) >= limit:
                break
        if source in _THREAD_BODY_SOURCES:
            deepened = 0
            for index, (title, url, _) in enumerate(unique[:8]):
                try:
                    await rate_limiter.wait_if_needed()
                    async with session.get(url) as response:
                        if response.status != 200:
                            continue
                        html = await response.text(errors="ignore")
                except Exception as exc:
                    print(f"[idea:{source}] firul nu a putut fi citit: {exc}")
                    continue
                body = extract_article_text(html)
                if len(body) > 80:
                    unique[index] = (title, url, body)
                    deepened += 1
            print(f"[idea:{source}] {len(unique)} titluri, {deepened} fire citite")
        else:
            print(f"[idea:{source}] {len(unique)} titluri")
    return contexts_from_pairs(source, unique, spec["region"])


async def _collect_github(rate_limiter, limit: int):
    url = "https://api.github.com/search/issues"
    params = {
        "q": '"feature request" OR "would be nice" is:issue is:open',
        "sort": "updated",
        "per_page": min(limit, 10),
    }
    headers = {"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"}
    payload = await _get_json(rate_limiter, url, params, headers)
    pairs = []
    for item in (payload or {}).get("items") or []:
        title = (item.get("title") or "").strip()
        body = (item.get("body") or "").strip()
        text = title if len(title) >= 28 else ""
        if body and not _PERSONAL_CRISIS.search(title):
            text = f"{title}. {body[:1500]}"
        link = item.get("html_url") or ""
        if len(text) < 28 or not link:
            continue
        pairs.append((text, link))
    return contexts_from_pairs("github", pairs[:limit], "us")


async def _collect_stackexchange(rate_limiter, limit: int):
    """softwarerecs este chiar «caut un program care să». DIY și workplace sunt durerea de lângă."""
    pairs = []
    per_site = max(2, limit // 3)
    for site in ("softwarerecs", "diy", "workplace"):
        payload = await _get_json(
            rate_limiter,
            "https://api.stackexchange.com/2.3/questions",
            {
                "order": "desc",
                "sort": "activity",
                "site": site,
                "pagesize": per_site,
                "filter": "withbody",
            },
            {"User-Agent": USER_AGENT},
        )
        for item in (payload or {}).get("items") or []:
            title = (item.get("title") or "").strip()
            body = re.sub(r"<[^>]+>", " ", item.get("body") or "")
            body = " ".join(body.split())
            text = f"{title}. {body[:1500]}".strip()
            link = item.get("link") or ""
            if len(text) < 28 or not link or _PERSONAL_CRISIS.search(text):
                continue
            pairs.append((text, link))
    return contexts_from_pairs("stackexchange", pairs[:limit], "us")


async def _collect_appstore(rate_limiter, filters: Optional[Dict], limit: int):
    """Recenziile de 1–2 stele spun funcția care lipsește."""
    country = "ro"
    language = ((filters or {}).get("language") or "all").lower()
    geo = str(((filters or {}).get("geography") or {}).get("level") or "global").lower()
    if geo in ("uk", "united_kingdom") or language == "en":
        country = "gb"
    if geo in ("us", "usa", "united_states"):
        country = "us"
    if geo in ("global", "") and language == "all":
        country = "us"
    search = await _get_json(
        rate_limiter,
        "https://itunes.apple.com/search",
        {"term": "invoice budget planner", "entity": "software", "limit": 2, "country": country},
        {"User-Agent": USER_AGENT},
    )
    pairs = []
    for app in (search or {}).get("results") or []:
        track_id = app.get("trackId")
        if not track_id:
            continue
        feed = await _get_json(
            rate_limiter,
            f"https://itunes.apple.com/{country}/rss/customerreviews/id={track_id}/sortBy=mostRecent/json",
            None,
            {"User-Agent": USER_AGENT},
        )
        entries = ((feed or {}).get("feed") or {}).get("entry") or []
        if isinstance(entries, dict):
            entries = [entries]
        app_name = app.get("trackName") or "app"
        for entry in entries:
            rating = str(((entry.get("im:rating") or {}).get("label") or ""))
            if rating not in ("1", "2"):
                continue
            content = ((entry.get("content") or {}).get("label") or "").strip()
            title = ((entry.get("title") or {}).get("label") or "").strip()
            text = f"{app_name}: {title}. {content}"
            text = " ".join(text.split())
            if len(text) < 28:
                continue
            link = ((entry.get("link") or {}).get("attributes") or {}).get("href") or app.get("trackViewUrl") or ""
            pairs.append((text[:500], link or f"https://apps.apple.com/app/id{track_id}"))
            if len(pairs) >= limit:
                break
    return contexts_from_pairs("appstore", pairs[:limit], country)


async def _get_json(rate_limiter, url: str, params: Optional[Dict], headers: Dict):
    try:
        await rate_limiter.wait_if_needed()
        timeout = aiohttp.ClientTimeout(total=20)
        connector = aiohttp.TCPConnector(ssl=_ssl_context())
        async with aiohttp.ClientSession(timeout=timeout, headers=headers, connector=connector) as session:
            async with session.get(url, params=params) as response:
                if response.status != 200:
                    print(f"[idea] {url} a răspuns {response.status}")
                    return None
                return await response.json(content_type=None)
    except Exception as exc:
        print(f"[idea] {url} nu a putut fi citit: {exc}")
        return None
