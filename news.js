// Malaysia news headlines - reads data/news-my.json (written by scripts/fetch_news.py).
(function () {
  const box = document.getElementById("news");
  if (!box) return;
  const list = box.querySelector(".news-list");
  const more = box.querySelector(".news-more");
  const STEP = 15;
  let items = [], topic = "All", shown = STEP;

  function ago(iso) {
    const mins = Math.round((Date.now() - new Date(iso)) / 60000);
    if (mins < 60) return `${Math.max(1, mins)}m ago`;
    if (mins < 60 * 24) return `${Math.round(mins / 60)}h ago`;
    return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  }

  function render() {
    const pick = topic === "All" ? items : items.filter((i) => i.topics.includes(topic));
    list.innerHTML = "";
    for (const it of pick.slice(0, shown)) {
      if (!/^https:\/\//.test(it.link)) continue;
      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = it.link; a.target = "_blank"; a.rel = "noopener";
      a.textContent = it.title;
      const meta = document.createElement("div");
      meta.className = "news-meta";
      for (const t of it.topics) {
        const tag = document.createElement("span");
        tag.className = "tag tag-" + t.toLowerCase();
        tag.textContent = t;
        meta.appendChild(tag);
      }
      const src = document.createElement("span");
      src.className = "muted";
      src.textContent = `${it.source} · ${ago(it.time)}`;
      src.title = new Date(it.time).toLocaleString();
      meta.appendChild(src);
      li.append(a, meta);
      list.appendChild(li);
    }
    if (!pick.length) list.innerHTML = '<li class="muted">No headlines in this topic right now.</li>';
    more.hidden = pick.length <= shown;
  }

  box.querySelectorAll("#news-topics button").forEach((b) => b.addEventListener("click", () => {
    box.querySelectorAll("#news-topics button").forEach((o) => o.classList.toggle("on", o === b));
    topic = b.dataset.topic; shown = STEP; render();
  }));
  more.addEventListener("click", () => { shown += STEP; render(); });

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
