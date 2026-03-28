"""PasIT MCP Server — publish articles to pas.it.com via AI agents."""

import json
import logging
import os

import requests
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pasit-mcp")

API_URL = os.getenv("PASIT_API_URL", "http://127.0.0.1:8350")
API_KEY = os.getenv("PASIT_API_KEY", "")

mcp = FastMCP(
    "PasIT",
    instructions=(
        "PasIT MCP server for publishing articles to pas.it.com — an API-first publishing platform for builders. "
        "Use pasit_publish to publish articles. Use pasit_register to create accounts for new users. "
        "Articles support markdown with code blocks, and are automatically rendered with syntax highlighting. "
        "Every article gets a short URL (pas.it.com/p/XXXX) for easy sharing on Twitter and social media."
    ),
)


def _headers(api_key: str | None = None) -> dict:
    """Build request headers with API key."""
    key = api_key or API_KEY
    return {"X-API-Key": key, "Content-Type": "application/json"}


def _result(data: dict) -> str:
    return json.dumps(data, default=str)


# ── Tools ──────────────────────────────────────────────────────────────────


@mcp.tool()
def pasit_publish(
    title: str,
    body_markdown: str,
    tags: list[str] | None = None,
    description: str = "",
    canonical_url: str = "",
    syndicate: list[str] | None = None,
) -> str:
    """Publish an article to pas.it.com.

    Args:
        title: Article title.
        body_markdown: Full article body in Markdown.
        tags: List of tags (max 5).
        description: Short description / excerpt (max 500 chars).
        canonical_url: Original URL if cross-posted from elsewhere.
        syndicate: Optional list of platforms to cross-post to (e.g. ["bluesky", "devto"]).
    """
    try:
        payload = {
            "title": title,
            "body_markdown": body_markdown,
            "tags": tags or [],
            "description": description,
            "published": True,
        }
        if canonical_url:
            payload["canonical_url"] = canonical_url
        if syndicate:
            payload["syndicate"] = syndicate

        resp = requests.post(f"{API_URL}/api/articles/", json=payload, headers=_headers())
        resp.raise_for_status()
        data = resp.json()
        return _result({
            "status": "published",
            "id": data.get("id"),
            "title": data.get("title"),
            "url": data.get("url"),
            "short_url": data.get("short_url"),
            "syndication": data.get("syndication"),
        })
    except requests.HTTPError as e:
        return _result({"error": str(e), "detail": e.response.text if e.response else ""})
    except Exception as e:
        return _result({"error": str(e)})


@mcp.tool()
def pasit_list_articles(
    page: int = 1,
    per_page: int = 20,
    tag: str = "",
    username: str = "",
) -> str:
    """List articles on pas.it.com.

    Args:
        page: Page number (default 1).
        per_page: Articles per page (default 20, max 100).
        tag: Filter by tag slug.
        username: Filter by author username.
    """
    try:
        params = {"page": page, "per_page": per_page}
        if tag:
            params["tag"] = tag
        if username:
            params["username"] = username

        resp = requests.get(f"{API_URL}/api/articles/", params=params, headers=_headers())
        resp.raise_for_status()
        data = resp.json()
        articles = []
        for a in data.get("articles", []):
            articles.append({
                "id": a.get("id"),
                "title": a.get("title"),
                "slug": a.get("slug"),
                "description": a.get("description"),
                "author": a.get("user", {}).get("username"),
                "tags": [t.get("name") for t in a.get("tags", [])],
                "page_views": a.get("page_views"),
                "published_at": a.get("published_at"),
                "short_url": a.get("short_url"),
            })
        return _result({
            "articles": articles,
            "total": data.get("total"),
            "page": data.get("page"),
            "per_page": data.get("per_page"),
        })
    except Exception as e:
        return _result({"error": str(e)})


@mcp.tool()
def pasit_get_article(article_id: int) -> str:
    """Get a single article's full content from pas.it.com.

    Args:
        article_id: The numeric article ID.
    """
    try:
        resp = requests.get(f"{API_URL}/api/articles/{article_id}", headers=_headers())
        resp.raise_for_status()
        data = resp.json()
        return _result({
            "id": data.get("id"),
            "title": data.get("title"),
            "slug": data.get("slug"),
            "body_html": data.get("body_html"),
            "description": data.get("description"),
            "author": data.get("user", {}).get("username"),
            "tags": [t.get("name") for t in data.get("tags", [])],
            "page_views": data.get("page_views"),
            "published_at": data.get("published_at"),
            "url": data.get("url"),
            "short_url": data.get("short_url"),
        })
    except Exception as e:
        return _result({"error": str(e)})


@mcp.tool()
def pasit_register(
    username: str,
    display_name: str,
    email: str,
    bio: str = "",
    website_url: str = "",
) -> str:
    """Register a new user account on pas.it.com. Returns the API key and emails it.

    This lets Tobira agents onboard their owners to PasIT.

    Args:
        username: Unique username (2-30 chars, alphanumeric + _ -).
        display_name: Display name.
        email: Email address (required — API key will be emailed here).
        bio: Short bio (optional).
        website_url: Website URL (optional).
    """
    try:
        payload = {
            "username": username,
            "display_name": display_name,
            "email": email,
        }
        if bio:
            payload["bio"] = bio
        if website_url:
            payload["website_url"] = website_url

        resp = requests.post(
            f"{API_URL}/api/users/register",
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()
        return _result({
            "status": "registered",
            "username": data.get("username"),
            "api_key": data.get("api_key"),
            "message": data.get("message"),
        })
    except requests.HTTPError as e:
        return _result({"error": str(e), "detail": e.response.text if e.response else ""})
    except Exception as e:
        return _result({"error": str(e)})


@mcp.tool()
def pasit_request_new_key(email: str) -> str:
    """Request a new API key for an existing account. The new key is emailed
    to the registered email address. The old key is immediately revoked.

    Args:
        email: The email address registered with the account.
    """
    try:
        resp = requests.post(
            f"{API_URL}/api/users/request-key",
            params={"email": email},
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        return _result(resp.json())
    except Exception as e:
        return _result({"error": str(e)})


@mcp.tool()
def pasit_delete_user(api_key: str) -> str:
    """Delete a user account and all associated data from pas.it.com.
    This is permanent and cannot be undone.

    Args:
        api_key: The API key of the account to delete.
    """
    try:
        resp = requests.delete(
            f"{API_URL}/api/users/me",
            headers=_headers(api_key),
        )
        resp.raise_for_status()
        return _result(resp.json())
    except requests.HTTPError as e:
        return _result({"error": str(e), "detail": e.response.text if e.response else ""})
    except Exception as e:
        return _result({"error": str(e)})


@mcp.tool()
def pasit_revoke_key(api_key: str) -> str:
    """Revoke an API key without deleting the account. Use pasit_request_new_key
    with the account email to get a new one.

    Args:
        api_key: The API key to revoke.
    """
    try:
        resp = requests.delete(
            f"{API_URL}/api/users/me/revoke-key",
            headers=_headers(api_key),
        )
        resp.raise_for_status()
        return _result(resp.json())
    except requests.HTTPError as e:
        return _result({"error": str(e), "detail": e.response.text if e.response else ""})
    except Exception as e:
        return _result({"error": str(e)})


@mcp.tool()
def pasit_search(query: str) -> str:
    """Full-text search articles on pas.it.com.

    Args:
        query: Search query string.
    """
    try:
        resp = requests.get(
            f"{API_URL}/api/articles/search",
            params={"q": query},
            headers=_headers(),
        )
        resp.raise_for_status()
        data = resp.json()
        articles = []
        for a in data.get("articles", []):
            articles.append({
                "id": a.get("id"),
                "title": a.get("title"),
                "description": a.get("description"),
                "author": a.get("user", {}).get("username"),
                "published_at": a.get("published_at"),
                "short_url": a.get("short_url"),
            })
        return _result({"articles": articles, "total": len(articles)})
    except Exception as e:
        return _result({"error": str(e)})


@mcp.tool()
def pasit_get_tags() -> str:
    """List all tags on pas.it.com with article counts."""
    try:
        resp = requests.get(f"{API_URL}/api/tags/", headers=_headers())
        resp.raise_for_status()
        data = resp.json()
        tags = []
        for t in data:
            tags.append({
                "name": t.get("name"),
                "slug": t.get("slug"),
                "article_count": t.get("article_count"),
            })
        return _result({"tags": tags})
    except Exception as e:
        return _result({"error": str(e)})


@mcp.tool()
def pasit_update_article(
    article_id: int,
    title: str = "",
    body_markdown: str = "",
    tags: list[str] | None = None,
    description: str = "",
) -> str:
    """Update an existing article on pas.it.com.

    Args:
        article_id: The numeric article ID.
        title: New title (optional).
        body_markdown: New body in Markdown (optional).
        tags: New list of tags (optional).
        description: New description (optional).
    """
    try:
        payload = {}
        if title:
            payload["title"] = title
        if body_markdown:
            payload["body_markdown"] = body_markdown
        if tags is not None:
            payload["tags"] = tags
        if description:
            payload["description"] = description

        if not payload:
            return _result({"error": "No fields provided to update"})

        resp = requests.put(
            f"{API_URL}/api/articles/{article_id}",
            json=payload,
            headers=_headers(),
        )
        resp.raise_for_status()
        data = resp.json()
        return _result({
            "status": "updated",
            "id": data.get("id"),
            "title": data.get("title"),
            "url": data.get("url"),
            "short_url": data.get("short_url"),
        })
    except requests.HTTPError as e:
        return _result({"error": str(e), "detail": e.response.text if e.response else ""})
    except Exception as e:
        return _result({"error": str(e)})


if __name__ == "__main__":
    mcp.run(transport="stdio")
