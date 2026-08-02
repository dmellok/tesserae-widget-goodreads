// goodreads_shelf — Goodreads bookshelf list + reading stats.
//
// Fragments: full (header + stats meta + list + now-reading), items (list
// only), stats (tile). Paints from Spectra tokens, sizes with container
// queries, no fetch, idempotent innerHTML.

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[c]);

const stars = (n) => {
  const r = Math.max(0, Math.min(5, Number(n) || 0));
  return "★".repeat(r) + "☆".repeat(5 - r);
};

export default function (shadow, ctx) {
  const data = ctx.data || {};
  const o = (ctx.cell && ctx.cell.options) || {};
  const fragment = (ctx.cell && ctx.cell.fragment) || "full";
  const title = o.title || "Bookshelf";
  const limit = Math.max(1, Number(o.limit) || 6);
  const covers = o.show_covers !== false;

  const styles = `
    <link rel="stylesheet" href="/static/style/spectra-widgets.css" />
    <style>
      .w { box-sizing: border-box; width: 100%; height: 100%;
           container-type: size; color: var(--text-primary); background: var(--surface); }
      .body { width: 100%; height: 100%; display: flex; flex-direction: column;
              padding: 5cqmin 6cqmin; gap: 2.5cqmin; overflow: hidden; }
      .head { display: flex; align-items: baseline; gap: 3cqmin; }
      .head .ph { color: var(--accent-4); font-size: 8cqmin; align-self: center; }
      .head .title { font-size: 7cqmin; font-weight: var(--fw-bold, 700); white-space: nowrap;
                     overflow: hidden; text-overflow: ellipsis; }
      .head .meta { margin-left: auto; font-size: 4.5cqmin; color: var(--text-secondary);
                    white-space: nowrap; }
      .rows { flex: 1; min-height: 0; display: flex; flex-direction: column; }
      .row { flex: 1; min-height: 0; display: flex; align-items: center; gap: 3cqmin;
             padding: 1.2cqmin 0; }
      .row + .row { border-top: 1px solid var(--surface-sunken); }
      .cover { height: 88%; aspect-ratio: 2 / 3; object-fit: cover;
               border-radius: 1cqmin; background: var(--surface-sunken); }
      .bmeta { flex: 1; min-width: 0; display: flex; flex-direction: column; }
      .btitle { font-size: 5cqmin; font-weight: var(--fw-bold, 700); white-space: nowrap;
                overflow: hidden; text-overflow: ellipsis; }
      .bsub { font-size: 3.8cqmin; color: var(--text-secondary); white-space: nowrap;
              overflow: hidden; text-overflow: ellipsis; }
      .bstars { font-size: 4.6cqmin; color: var(--accent-4); letter-spacing: 0.1em;
                white-space: nowrap; }
      .bstars .none { color: var(--text-secondary); }
      .current { display: flex; align-items: center; gap: 2cqmin; font-size: 4.2cqmin;
                 color: var(--text-secondary); white-space: nowrap; overflow: hidden;
                 text-overflow: ellipsis; }
      .current .ph { color: var(--accent-4); }
      .current b { color: var(--text-primary); }
      .tile { width: 100%; height: 100%; display: flex; flex-direction: column;
              align-items: center; justify-content: center; gap: 1.5cqmin; padding: 6cqmin;
              background: var(--surface-sunken); border-radius: 4cqmin; }
      .tile-value { font-size: 30cqmin; font-weight: 700; line-height: 1;
                    font-variant-numeric: tabular-nums; }
      .tile-label { font-size: 7cqmin; color: var(--text-secondary); }
      .tile-sub { font-size: 6cqmin; color: var(--text-secondary); }
      .empty { flex: 1; display: flex; align-items: center; justify-content: center;
               text-align: center; color: var(--text-secondary); font-size: 6cqmin;
               padding: 6cqmin; }
    </style>`;

  const wrap = (inner) => {
    shadow.innerHTML = `${styles}<div class="w"><div class="body">${inner}</div></div>`;
  };

  if (data.error) {
    wrap(`<div class="empty">${esc(data.error)}</div>`);
    return;
  }

  const books = (data.books || []).slice(0, limit);
  const st = data.stats || {};
  const metaBits = [];
  if (st.count) metaBits.push(`${st.count} books`);
  if (st.avg_rating) metaBits.push(`★ ${st.avg_rating}`);
  const meta = metaBits.join(" · ");

  const rows = books.length
    ? books
        .map((b) => {
          const sub = [b.author, b.read_display ? `read ${b.read_display}` : ""]
            .filter(Boolean)
            .join(" · ");
          const starHtml = b.rating
            ? esc(stars(b.rating))
            : `<span class="none">${b.avg_rating ? "★ " + esc(b.avg_rating) : "–"}</span>`;
          return (
            `<div class="row">` +
            (covers && b.image ? `<img class="cover" src="${esc(b.image)}" alt="" />` : "") +
            `<div class="bmeta"><span class="btitle">${esc(b.title)}</span>` +
            `<span class="bsub">${esc(sub)}</span></div>` +
            `<span class="bstars">${starHtml}</span></div>`
          );
        })
        .join("")
    : `<div class="empty">Shelf is empty.</div>`;
  const rowsBlock = `<div class="rows">${rows}</div>`;

  const cur = (data.current || [])[0];
  const currentHtml = cur
    ? `<div class="current"><i class="ph ph-bold ph-bookmark-simple"></i>` +
      `<span>Now reading: <b>${esc(cur.title)}</b>${cur.author ? " · " + esc(cur.author) : ""}</span></div>`
    : "";

  switch (fragment) {
    case "items":
      wrap(rowsBlock);
      break;
    case "stats": {
      const subBits = [];
      if (st.this_year) subBits.push(`${st.this_year} this year`);
      if (st.pages) subBits.push(`${Number(st.pages).toLocaleString()} pages`);
      wrap(
        `<div class="tile"><div class="tile-value">${st.count ?? "–"}</div>` +
          `<div class="tile-label">${st.avg_rating ? "★ " + st.avg_rating + " avg" : "books"}</div>` +
          (subBits.length ? `<div class="tile-sub">${esc(subBits.join(" · "))}</div>` : "") +
          `</div>`
      );
      break;
    }
    default:
      wrap(
        `<div class="head"><i class="ph ph-bold ph-books"></i>` +
          `<span class="title">${esc(data.user ? `${data.user} · ${title}` : title)}</span>` +
          (meta ? `<span class="meta">${esc(meta)}</span>` : "") +
          `</div>` +
          rowsBlock +
          currentHtml
      );
  }
}
