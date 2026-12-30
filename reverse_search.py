from pathlib import Path
from typing import Any

import httpx

from .config import settings


DEMO_RESULTS = [
    {
        "title": "Demo appearance - publicly accessible source",
        "source_url": "https://example.com/demo-forensic-source",
        "platform": "Example (Demo)",
        "thumbnail_url": None,
        "publication_date": None,
        "similarity": None,
        "demo": True,
    },
    {
        "title": "Demo matching media record",
        "source_url": "https://example.org/demo-media-record",
        "platform": "Example.org (Demo)",
        "thumbnail_url": None,
        "publication_date": None,
        "similarity": None,
        "demo": True,
    },
]


def _demo_response() -> dict[str, Any]:
    return {
        "status": "demo",
        "provider": "Demo mode",
        "message": "No live reverse-image provider is configured. These are clearly labelled sample records.",
        "results": DEMO_RESULTS,
    }


def _parse_platform(source_url: str, host_domain: str | None) -> str:
    if host_domain:
        return host_domain
    try:
        from urllib.parse import urlparse
        host = urlparse(source_url).hostname
        return host or "Public source"
    except Exception:
        return "Public source"


def _walk_result_objects(payload: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []

    def visit(value: Any) -> None:
        if isinstance(value, dict):
            has_source = any(
                key in value
                for key in ("hostPageUrl", "hostPageDisplayUrl", "webSearchUrl")
            )
            if has_source:
                found.append(value)
            for nested in value.values():
                visit(nested)
        elif isinstance(value, list):
            for nested in value:
                visit(nested)

    visit(payload)
    return found


async def reverse_search_image(path: Path) -> dict[str, Any]:
    provider = settings.reverse_search_provider.lower().strip()
    api_key = settings.bing_visual_search_key.strip()

    if provider != "bing" or not api_key:
        if settings.reverse_search_demo_mode:
            return _demo_response()
        return {
            "status": "configuration_required",
            "provider": "Bing Visual Search",
            "message": (
                "Live reverse-image search is not configured. Set "
                "REVERSE_SEARCH_PROVIDER=bing and BING_VISUAL_SEARCH_KEY."
            ),
            "results": [],
        }

    headers = {
        "Ocp-Apim-Subscription-Key": api_key,
        "X-BingApis-SDK": "Python",
    }
    try:
        content = path.read_bytes()
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.bing.microsoft.com/v7.0/images/visualsearch",
                headers=headers,
                files={"image": (path.name, content, "application/octet-stream")},
            )
        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPStatusError as exc:
        return {
            "status": "provider_error",
            "provider": "Bing Visual Search",
            "message": f"The provider returned HTTP {exc.response.status_code}.",
            "results": [],
        }
    except Exception:
        return {
            "status": "provider_error",
            "provider": "Bing Visual Search",
            "message": "The live provider request failed. No search results were fabricated.",
            "results": [],
        }

    results = []
    seen_urls = set()
    for item in _walk_result_objects(payload):
        source_url = (
            item.get("hostPageUrl")
            or item.get("hostPageDisplayUrl")
            or item.get("webSearchUrl")
        )
        if not isinstance(source_url, str) or not source_url or source_url in seen_urls:
            continue
        seen_urls.add(source_url)
        results.append({
            "title": item.get("name") or "Matching media appearance",
            "source_url": source_url,
            "platform": _parse_platform(source_url, item.get("hostPageDomainName")),
            "thumbnail_url": item.get("thumbnailUrl") or item.get("thumbnail", {}).get("thumbnailUrl"),
            "publication_date": item.get("datePublished"),
            "similarity": item.get("similarity"),
            "demo": False,
        })

    return {
        "status": "completed",
        "provider": "Bing Visual Search",
        "message": f"{len(results)} live result(s) returned by the configured provider.",
        "results": results,
    }
