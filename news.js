// Malaysia news that could move Bursa stocks or USD/MYR - reads data/news-my.json
// (written by scripts/fetch_news.py). Headline in white bold, publisher's summary in amber.
(function () {
  const box = document.getElementById("news");
  if (!box) return;
  const list = box.querySelector(".news-list");
  const more = box.querySelector(".news-more:not(.news-less)");
  const less = box.querySelector(".news-less");
  const STEP = 4;
  let items = [], tag = "All", shown = STEP;

  function when(iso) {
    const d = new Date(iso);
    const today = new Date().toDateString() === d.toDateString();
    return today
      ? d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", hour12: false })
      : d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  }

  function stockLabel(symbol) {
    const s = typeof state !== "undefined" && state.data && state.data.stocks.find((x) => x.symbol === symbol);
    return s ? s.label || s.symbol : symbol;
  }

  function render() {
    const pick = tag === "All" ? items : items.filter((i) => i.tags.includes(tag));
    list.innerHTML = "";
    for (const it of pick.slice(0, shown)) {
      if (!/^https:\/\//.test(it.link)) continue;
      const li = document.createElement("li");
      const time = document.createElement("time");
      time.dateTime = it.time;
      time.title = new Date(it.time).toLocaleString();
      time.textContent = when(it.time);
      const body = document.createElement("div");
      const a = document.createElement("a");
      a.href = it.link; a.target = "_blank"; a.rel = "noopener";
      a.textContent = it.title;
      const parts = [a];
      if (it.summary) {
        const p = document.createElement("p");
        p.className = "news-summary";
        p.textContent = it.summary;
        parts.push(p);
      }
      const meta = document.createElement("div");
      meta.className = "news-meta";
      for (const sym of it.stocks || []) {
        const b = document.createElement("button");
        b.className = "chip chip-stock";
        b.textContent = stockLabel(sym);
        b.title = "Show this stock's chart";
        b.addEventListener("click", () => {
          if (typeof select === "function") select(sym);
          document.getElementById("detail").scrollIntoView({ behavior: "smooth" });
        });
        meta.appendChild(b);
      }
      for (const t of it.global ? [...it.tags, "Global"] : it.tags) {
        const c = document.createElement("span");
        c.className = "chip";
        c.textContent = t;
        meta.appendChild(c);
      }
      const src = document.createElement("span");
      src.className = "news-src";
      src.textContent = it.source;
      meta.appendChild(src);
      body.append(...parts, meta);
      li.append(time, body);
      list.appendChild(li);
    }
    if (!pick.length) list.innerHTML = '<li class="news-empty">No market-moving headlines here right now.</li>';
    more.hidden = pick.length <= shown;
    less.hidden = shown <= STEP || pick.length <= STEP;
  }

  box.querySelectorAll("#news-tags button").forEach((b) => b.addEventListener("click", () => {
    box.querySelectorAll("#news-tags button").forEach((o) => o.classList.toggle("on", o === b));
    tag = b.dataset.tag; shown = STEP; render();
  }));
  more.addEventListener("click", () => { shown += STEP; render(); });
  less.addEventListener("click", () => {
    shown = STEP; render();
    if (box.getBoundingClientRect().top < 0) box.scrollIntoView({ behavior: "smooth" });
  });

  // Stock names (MAYBANK...) come from the price data, which may load after the news.
  document.addEventListener("prices-loaded", () => { if (items.length) render(); });

  fetch(box.dataset.src, { cache: "no-cache" })
    .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
    .then((d) => {
      items = d.items || [];
      box.querySelector(".news-updated").textContent =
        "Updated " + new Date(d.updated).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
      render();
    })
    .catch(() => { box.hidden = true; });
})();
