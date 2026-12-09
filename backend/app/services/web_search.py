import re
from datetime import date, datetime, timezone
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import httpx
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

from ..database import get_database


TAVILY_SEARCH_URL = "https://api.tavily.com/search"
NON_TEMPORAL_CURRENT_CONTEXT = re.compile(
    r"\b(current|currently)\s+(?:working\s+)?"
    r"(directory|thread|process|function|class|variable|index|object|request|context|model)\b",
    re.IGNORECASE,
)
EXPLICIT_LIVE_SIGNAL = re.compile(
    r"\b(today|tonight|yesterday|tomorrow|latest|recent|recently|newest|"
    r"breaking|live|real[\s-]?time|news|weather|prices?|pricing|scores?|"
    r"release date|right now|as of now)\b",
    re.IGNORECASE,
)
TIME_SENSITIVE_PATTERNS = (
    re.compile(
        r"\b(latest|current|currently|today|tonight|yesterday|tomorrow|recent|"
        r"recently|newest|breaking|live|real[\s-]?time|up[\s-]?to[\s-]?date|"
        r"as of now|right now|this (week|month|year)|last (week|month|year)|"
        r"current time|current date|what time is it)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(news|current events|weather|stock (prices?|market)|share prices?|"
        r"exchange rates?|sports? scores?|election results?|bitcoin price)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bprice of\b|\bhow much (does|do|is)\b", re.IGNORECASE),
    re.compile(
        r"\b(mlas?|m\.l\.a\.?|member of (the )?legislative assembly|"
        r"legislative assembly|constituencies|constituency|niyojakavargam|"
        r"elected representatives?)\b",
        re.IGNORECASE,
    ),
)
SEARCH_CATEGORIES = {
    "gold": re.compile(r"\b(gold (rate|rates|price|prices)|bullion|ibja)\b", re.IGNORECASE),
    "weather": re.compile(r"\b(weather|temperature|forecast|rainfall|humidity)\b", re.IGNORECASE),
    "stocks": re.compile(r"\b(stock|stocks|share price|shares|equities|market index|ticker)\b", re.IGNORECASE),
    "news": re.compile(r"\b(news|current events|breaking|election results|headlines)\b", re.IGNORECASE),
}


class WebSearchError(Exception):
    pass


class SearchLimitUnavailable(Exception):
    pass


def has_todays_publication_date(source: dict[str, str]) -> bool:
    published_at = source.get("publishedAt", "").strip()
    if not published_at:
        return False

    try:
        # Tavily may return a date or an ISO datetime, including a trailing Z.
        published_date = datetime.fromisoformat(
            published_at.replace("Z", "+00:00")
        ).date()
    except ValueError:
        try:
            published_date = date.fromisoformat(published_at)
        except ValueError:
            return False

    today_in_india = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    return published_date == today_in_india


def requires_web_search(query: str) -> bool:
    if NON_TEMPORAL_CURRENT_CONTEXT.search(query) and not EXPLICIT_LIVE_SIGNAL.search(query):
        return False
    return classify_search_category(query) is not None or any(
        pattern.search(query) for pattern in TIME_SENSITIVE_PATTERNS
    )


def classify_search_category(query: str) -> str | None:
    for category, pattern in SEARCH_CATEGORIES.items():
        if pattern.search(query):
            return category
    if any(pattern.search(query) for pattern in TIME_SENSITIVE_PATTERNS):
        return "general"
    return None


async def reserve_daily_search_slot(daily_limit: int) -> bool:
    if daily_limit <= 0:
        return False

    date_key = datetime.now(timezone.utc).date().isoformat()
    try:
        collection = get_database().web_search_usage
        await collection.update_one(
            {"_id": date_key},
            {
                "$setOnInsert": {
                    "count": 0,
                    "date": date_key,
                }
            },
            upsert=True,
        )
    except DuplicateKeyError:
        pass
    except (PyMongoError, RuntimeError) as error:
        raise SearchLimitUnavailable from error

    try:
        result = await collection.find_one_and_update(
            {"_id": date_key, "count": {"$lt": daily_limit}},
            {"$inc": {"count": 1}},
            return_document=ReturnDocument.AFTER,
        )
    except (PyMongoError, RuntimeError) as error:
        raise SearchLimitUnavailable from error

    return result is not None


async def search_tavily(query: str, api_key: str) -> list[dict[str, str]]:
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(12.0, connect=4.0)
        ) as client:
            response = await client.post(
                TAVILY_SEARCH_URL,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "query": query[:500],
                    "search_depth": "basic",
                    "max_results": 5,
                    "topic": (
                        "news" if classify_search_category(query) == "news"
                        else "finance" if classify_search_category(query) in {"gold", "stocks"}
                        else "general"
                    ),
                    "max_age_hours": 0,
                    "include_answer": False,
                    "include_raw_content": False,
                    "auto_parameters": False,
                },
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.TimeoutException as error:
        raise WebSearchError(
            "Tavily search timed out; no current sources were used."
        ) from error
    except httpx.HTTPStatusError as error:
        status_code = error.response.status_code
        if status_code == 429:
            message = "Tavily's rate or credit limit was reached; no current answer was generated."
        elif status_code in {401, 403}:
            message = "Tavily rejected its server key; check TAVILY_API_KEY."
        else:
            message = f"Tavily search failed (HTTP {status_code}); no current sources were used."
        raise WebSearchError(message) from error
    except httpx.HTTPError as error:
        raise WebSearchError(
            "Could not connect to Tavily; no current sources were used."
        ) from error
    except (ValueError, TypeError) as error:
        raise WebSearchError(
            "Tavily returned an invalid response; no current sources were used."
        ) from error

    raw_results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(raw_results, list):
        raise WebSearchError(
            "Tavily returned no usable sources; no current answer was generated."
        )

    sources = []
    seen_urls = set()
    for result in raw_results:
        if not isinstance(result, dict):
            continue
        url = str(result.get("url") or "").strip()
        try:
            parsed_url = urlsplit(url)
        except ValueError:
            continue
        if (
            parsed_url.scheme not in {"http", "https"}
            or not parsed_url.netloc
            or parsed_url.username
            or parsed_url.password
            or url in seen_urls
        ):
            continue
        seen_urls.add(url)
        sources.append(
            {
                "title": str(result.get("title") or parsed_url.netloc).strip()[:200],
                "url": url[:2048],
                "snippet": str(result.get("content") or "").strip()[:1200],
                "sourceName": parsed_url.hostname or parsed_url.netloc,
                "publishedAt": str(result.get("published_date") or "").strip()[:100],
            }
        )
        if len(sources) == 5:
            break

    if not sources:
        raise WebSearchError(
            "Tavily returned no usable sources; no current answer was generated."
        )
    return sources


async def search_web(query: str, settings) -> list[dict[str, str]]:
    if not settings.web_search_enabled:
        raise WebSearchError(
            "Live web search is disabled; no current sources were used."
        )
    if not settings.tavily_api_key:
        raise WebSearchError(
            "Tavily is not configured; no current sources were used."
        )

    try:
        reserved = await reserve_daily_search_slot(settings.web_search_daily_limit)
    except SearchLimitUnavailable as error:
        raise WebSearchError(
            "Could not verify the daily web-search limit; search was not run."
        ) from error
    if not reserved:
        raise WebSearchError(
            "The daily web-search limit has been reached; no current answer was generated."
        )

    sources = await search_tavily(query, settings.tavily_api_key)
    if classify_search_category(query) == "gold":
        sources = [
            source for source in sources
            if has_todays_publication_date(source)
        ]
        if not sources:
            raise WebSearchError(
                "I couldn't verify today's gold price from a source dated today."
            )
    if not sources:
        raise WebSearchError(
            "Tavily returned no usable sources; no current answer was generated."
        )
    return sources
