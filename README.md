# Goodreads Shelf — Tesserae widget

A Goodreads bookshelf for [Tesserae](https://github.com/dmellok/tesserae-widgets) e-ink dashboards: recent reads with covers, your ratings as stars, a now-reading line, and reading stats (count, average rating, pages, books this year).

## How it works

Goodreads retired its public API in 2020, but public profiles still serve per-shelf RSS feeds. This widget reads

```
https://www.goodreads.com/review/list_rss/<user_id>?shelf=read|currently-reading|to-read
```

server-side — **no API key**, but the profile must be public.

## Setup

Set your Goodreads **user ID** (the number in your profile URL, `goodreads.com/user/show/<id>`) in the plugin settings — a pasted profile URL works too. A per-cell override lets different cells show different people's shelves.

## Options

Shelf (read / currently reading / want to read), title, books shown, cover art on/off, refresh interval. The read shelf is sorted by finish date and also pulls the currently-reading shelf for the now-reading footer.

## Fragments

- `items` — the book list alone.
- `stats` — a big-number tile (book count, average rating, pages, this year).

Results are cached server-side with a last-good stale fallback, so a Goodreads hiccup never blanks the dashboard.

## Install

Install from the Tesserae widget marketplace (`goodreads_shelf`), or drop the `goodreads_shelf/` folder into your Tesserae plugins directory.
