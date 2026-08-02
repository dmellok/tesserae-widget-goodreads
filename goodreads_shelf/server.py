"""goodreads_shelf — a Goodreads bookshelf from the public shelf RSS feed.

Goodreads retired its public API in 2020, but public profiles still serve
per-shelf RSS at /review/list_rss/<user_id>?shelf=<shelf> with the user's
rating, read date, cover art and page count per book. That feed is the whole
data source here: no key, but the profile must be public.

Runs on the Tesserae side, never the client. Returns a JSON-serialisable
dict, or {"error": "friendly message"}; never raises — helpers hand back
``(value, error)`` tuples so the failure path stays a plain return.

The read shelf is sorted by finish date (falling back to date added), and a
small stats block (count, average rating, pages, books this year) is
computed over the fetched window. When rendering the "read" shelf we also
pull the currently-reading shelf so the client can show a now-reading line.
"""

from __future__ import annotations

import contextlib
import json
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

RSS_BASE = "https://www.goodreads.com/review/list_rss"
USER_AGENT = "Mozilla/5.0 (compatible; tesserae/0.1 goodreads_shelf)"
HTTP_TIMEOUT_S = 10
MAX_BOOKS = 50
SHELVES = ("read", "currently-reading", "to-read")

ERR_NO_USER = (
    "Set your Goodreads user ID (the number in your profile URL, "
    "goodreads.com/user/show/<id>) in the widget settings."
)
ERR_NOT_FOUND = "Goodreads profile not found — check the user ID and make the profile public."


def _fetch_text(url: str, *, retry: bool = True) -> tuple[str | None, str | None]:
    """GET a URL → (body text, None) or (None, friendly error)."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S) as resp:
            return resp.read().decode("utf-8", "replace"), None
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None, ERR_NOT_FOUND
        if err.code in (401, 403):
            return None, "Goodreads refused the request — the shelf may be private."
        return None, "Couldn't load Goodreads right now."
    except (urllib.error.URLError, TimeoutError, OSError):
        if retry:
            time.sleep(1.0)
            return _fetch_text(url, retry=False)
        return None, "Couldn't reach Goodreads right now."


def _to_int(value: Any) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _to_float(value: Any) -> float | None:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def _epoch(rfc822: str) -> int | None:
    """RFC-822 date from the feed → epoch seconds, or None."""
    if not rfc822:
        return None
    try:
        return int(parsedate_to_datetime(rfc822).timestamp())
    except (TypeError, ValueError):
        return None


def _month_year(epoch: int | None) -> str:
    if not epoch:
        return ""
    return datetime.fromtimestamp(epoch, UTC).strftime("%b %Y")


# "Children of Ruin (Children of Time, #2)" → ("Children of Ruin",
# "Children of Time", 2.0). Series-less titles pass through unchanged.
_SERIES_RE = re.compile(r"^(.*?)\s*\((.+?),?\s*#(\d+(?:\.\d+)?)\)\s*$")


def _split_series(title: str) -> tuple[str, str, float | None]:
    m = _SERIES_RE.match(title)
    if not m:
        return title, "", None
    return m.group(1), m.group(2), _to_float(m.group(3))


def _user_id_from(raw: str) -> str:
    """Accept a bare id or a pasted profile URL; keep just the number."""
    m = re.search(r"(\d+)", raw or "")
    return m.group(1) if m else ""


def _book_from_item(item: ET.Element) -> dict[str, Any]:
    def text(tag: str) -> str:
        return (item.findtext(tag) or "").strip()

    title_full = text("title")
    title, series, series_num = _split_series(title_full)
    read_at = _epoch(text("user_read_at"))
    added_at = _epoch(text("user_date_added"))
    rating = _to_int(text("user_rating")) or 0
    image = (
        text("book_large_image_url")
        or text("book_medium_image_url")
        or text("book_image_url")
    )
    return {
        "title": title,
        "title_full": title_full,
        "series": series,
        "series_num": series_num,
        "author": text("author_name"),
        "rating": rating,
        "avg_rating": _to_float(text("average_rating")),
        "year": _to_int(text("book_published")),
        "pages": _to_int(item.findtext("book/num_pages")),
        "read_at": read_at,
        "read_display": _month_year(read_at),
        "added_at": added_at,
        "image": image,
        "shelves": text("user_shelves"),
    }


def _parse_rss(xml_text: str) -> tuple[dict[str, Any] | None, str | None]:
    """Feed XML → {"user":…, "books":[…]} or a friendly error."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return None, "Goodreads sent an unreadable feed — is the profile public?"
    channel = root.find("channel")
    if channel is None:
        return None, "Goodreads sent an unreadable feed — is the profile public?"
    # Channel title reads "<Name>'s bookshelf: read".
    chan_title = (channel.findtext("title") or "").strip()
    user = chan_title.split("'s bookshelf")[0].strip() if "'s bookshelf" in chan_title else ""
    books = [_book_from_item(item) for item in channel.findall("item")]
    return {"user": user, "books": books}, None


def _shelf_url(user_id: str, shelf: str) -> str:
    return f"{RSS_BASE}/{user_id}?shelf={shelf}"


def _sorted_books(books: list[dict[str, Any]], shelf: str) -> list[dict[str, Any]]:
    if shelf != "read":
        return books  # feed order: most recently added first
    return sorted(books, key=lambda b: b.get("read_at") or b.get("added_at") or 0, reverse=True)


def _stats(books: list[dict[str, Any]]) -> dict[str, Any]:
    rated = [b["rating"] for b in books if b.get("rating")]
    this_year = datetime.now(UTC).year
    return {
        "count": len(books),
        "avg_rating": round(sum(rated) / len(rated), 1) if rated else None,
        "five_star": sum(1 for r in rated if r == 5),
        "pages": sum(b["pages"] for b in books if b.get("pages")) or None,
        "this_year": sum(
            1
            for b in books
            if b.get("read_at")
            and datetime.fromtimestamp(b["read_at"], UTC).year == this_year
        ),
    }


def _build(user_id: str, shelf: str) -> tuple[dict[str, Any] | None, str | None]:
    body, err = _fetch_text(_shelf_url(user_id, shelf))
    if err or body is None:
        return None, err or "Couldn't load Goodreads right now."
    parsed, err = _parse_rss(body)
    if err or parsed is None:
        return None, err or "Couldn't read the Goodreads feed."
    books = _sorted_books(parsed["books"], shelf)[:MAX_BOOKS]

    result: dict[str, Any] = {
        "user": parsed["user"],
        "shelf": shelf,
        "books": books,
        "stats": _stats(books),
        "fetched_at": int(time.time()),
    }

    # A now-reading strip alongside the read shelf (best-effort: a failure
    # here shouldn't blank the main list).
    if shelf == "read":
        current: list[dict[str, Any]] = []
        cur_body, cur_err = _fetch_text(_shelf_url(user_id, "currently-reading"))
        if cur_err is None and cur_body is not None:
            cur_parsed, _ = _parse_rss(cur_body)
            if cur_parsed:
                current = cur_parsed["books"][:3]
        result["current"] = current
    return result, None


def fetch(
    options: dict[str, Any], settings: dict[str, Any], *, ctx: dict[str, Any]
) -> dict[str, Any]:
    user_id = _user_id_from(
        str(options.get("user_id") or "").strip() or str(settings.get("user_id") or "").strip()
    )
    shelf = str(options.get("shelf") or "read").strip()
    if shelf not in SHELVES:
        shelf = "read"
    try:
        refresh_min = max(5, int(options.get("refresh_min", 60)))
    except (TypeError, ValueError):
        refresh_min = 60

    if not user_id:
        return {"error": ERR_NO_USER}

    cache_path: Path | None = None
    if ctx.get("data_dir"):
        cache_dir = Path(ctx["data_dir"])
        with contextlib.suppress(OSError):
            cache_dir.mkdir(parents=True, exist_ok=True)
        cache_path = cache_dir / f"result_{user_id}_{shelf}.json"

    now = int(time.time())
    cached: dict[str, Any] | None = None
    if cache_path is not None and cache_path.exists():
        with contextlib.suppress(OSError, json.JSONDecodeError):
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
        if cached is not None and now - int(cache_path.stat().st_mtime) < refresh_min * 60:
            return cached

    result, err = _build(user_id, shelf)
    if err or result is None:
        if cached is not None:  # last-good fallback beats an error card
            cached["stale"] = True
            return cached
        return {"error": err or "Couldn't load Goodreads right now."}

    if cache_path is not None:
        with contextlib.suppress(OSError):
            cache_path.write_text(json.dumps(result), encoding="utf-8")
    return result
