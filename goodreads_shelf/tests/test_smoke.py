"""Smoke tests for goodreads_shelf: parsing + option handling, no network."""

from __future__ import annotations

import server

SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Kayden's bookshelf: read</title>
    <item>
      <title>Children of Ruin (Children of Time, #2)</title>
      <author_name>Adrian Tchaikovsky</author_name>
      <user_rating>4</user_rating>
      <user_read_at>Sat, 14 Jun 2025 00:00:00 +0000</user_read_at>
      <user_date_added>Mon, 02 Jun 2025 10:00:00 +0000</user_date_added>
      <average_rating>4.24</average_rating>
      <book_published>2019</book_published>
      <book_image_url>https://images.gr-assets.com/books/x._SX98_.jpg</book_image_url>
      <book id="40376072"><num_pages>565</num_pages></book>
      <user_shelves></user_shelves>
    </item>
    <item>
      <title>Children of Time (Children of Time, #1)</title>
      <author_name>Adrian Tchaikovsky</author_name>
      <user_rating>5</user_rating>
      <user_read_at>Fri, 14 Mar 2025 00:00:00 +0000</user_read_at>
      <user_date_added>Sat, 01 Mar 2025 10:00:00 +0000</user_date_added>
      <average_rating>4.30</average_rating>
      <book_published>2015</book_published>
      <book_image_url></book_image_url>
      <book id="25499718"><num_pages>600</num_pages></book>
      <user_shelves></user_shelves>
    </item>
  </channel>
</rss>
"""


def test_fetch_without_user_id_returns_friendly_error():
    out = server.fetch({}, {}, ctx={})
    assert "error" in out
    assert "user ID" in out["error"]


def test_parse_rss_extracts_books_and_user():
    parsed, err = server._parse_rss(SAMPLE_RSS)
    assert err is None
    assert parsed["user"] == "Kayden"
    assert len(parsed["books"]) == 2
    book = parsed["books"][0]
    assert book["title"] == "Children of Ruin"
    assert book["series"] == "Children of Time"
    assert book["series_num"] == 2.0
    assert book["rating"] == 4
    assert book["pages"] == 565
    assert book["read_display"] == "Jun 2025"


def test_parse_rss_garbage_is_friendly():
    parsed, err = server._parse_rss("this is not xml")
    assert parsed is None
    assert "feed" in err


def test_sorted_books_read_shelf_by_read_date():
    parsed, _ = server._parse_rss(SAMPLE_RSS)
    ordered = server._sorted_books(parsed["books"], "read")
    assert [b["title"] for b in ordered] == ["Children of Ruin", "Children of Time"]


def test_stats_over_books():
    parsed, _ = server._parse_rss(SAMPLE_RSS)
    st = server._stats(parsed["books"])
    assert st["count"] == 2
    assert st["avg_rating"] == 4.5
    assert st["five_star"] == 1
    assert st["pages"] == 1165


def test_user_id_from_url():
    assert server._user_id_from("https://www.goodreads.com/user/show/12345-kay") == "12345"
    assert server._user_id_from("98765") == "98765"
    assert server._user_id_from("") == ""
