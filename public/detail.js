/* One static, linkable page per wallpaper. Enhance just the current series. */
(() => {
  "use strict";

  const $ = selector => document.querySelector(selector);
  const viewer = $("#viewer");
  const rows = JSON.parse($("#sequence").textContent);
  const frames = [...document.querySelectorAll(".frame")];
  const turns = [...document.querySelectorAll("[data-turn]")];
  const big = $(".big");
  const main = $(".big img");
  const canvas = $(".canvas");
  const large = $(".canvas img");
  const download = $(".download");
  const zh = document.documentElement.lang === "zh-Hans";
  const home = $(".brand").pathname;
  const wrap = i => (i + rows.length) % rows.length;
  const path = id => home + "w/" + id + "/";
  const indexForURL = () => rows.findIndex(row => path(row.id) === location.pathname);
  let selected = rows.findIndex(row => row.id === download.dataset.id);
  if (selected < 0) return;

  function syncHead(item) {
    const canonical = $('link[rel="canonical"]');
    const url = new URL(path(item.id), canonical.href).href;
    canonical.href = url;
    document.title = item.pageTitle;
    $('meta[name="description"]').content = item.summary;
    const og = {
      title: item.pageTitle, description: item.summary, url,
      image: item.full, "image:alt": item.alt, "image:width": item.w,
      "image:height": item.h, "image:type": item.format && "image/" + item.format.toLowerCase()
    };
    for (const [key, value] of Object.entries(og)) {
      const tag = $('meta[property="og:' + key + '"]');
      if (tag) tag.content = value;
    }
    for (const link of document.querySelectorAll('link[rel="alternate"],.lang')) {
      const prefix = link.hreflang === "zh-Hans" ? "/zh/" : "/";
      link.href = new URL(prefix + "w/" + item.id + "/", link.href).href;
    }
    const schema = $('script[type="application/ld+json"]');
    const graph = JSON.parse(schema.textContent);
    const page = graph["@graph"].find(row => row["@type"] === "ItemPage");
    const image = page.mainEntity;
    Object.assign(page, {
      url, "@id": url + "#page", description: item.summary,
      name: item.pageTitle.replace(/ · Unfold Paper$/, "")
    });
    Object.assign(image, {
      "@id": url + "#image", name: item.title, description: item.alt,
      contentUrl: item.full, thumbnailUrl: new URL(item.thumb, url).href,
      width: item.w, height: item.h, encodingFormat: og["image:type"] || undefined
    });
    page.primaryImageOfPage["@id"] = image["@id"];
    Object.assign(page.breadcrumb.itemListElement.at(-1), { name: item.title, item: url });
    schema.textContent = JSON.stringify(graph);
  }

  function preview(item, sizes, priority = "high") {
    const next = new Image();
    next.fetchPriority = priority;
    next.sizes = sizes;
    if (item.srcset) next.srcset = item.srcset;
    next.src = item.preview;
    return next;
  }

  // Keep at most one predicted image. Never fetch a download or speculate on
  // the initial visit. On a slow connection wait for an explicit selection.
  let warmup, predicted;
  function prepare(index) {
    const item = rows[wrap(index)];
    const connection = navigator.connection;
    if (document.hidden || item === rows[selected] || item.preview === item.full ||
        connection?.saveData || /2g|3g/.test(connection?.effectiveType)) return;
    const sizes = viewer.open ? "100vw" : main.sizes;
    if (predicted?.item === item && predicted.image.sizes === sizes) return;
    predicted = { item, image: preview(item, sizes, "low") };
  }

  // Use a decoded thumbnail while the browser fetches the selected resolution.
  const pending = new WeakMap();
  function paint(target, item, sizes, keepCurrent = false, direction = 0) {
    const small = frames[selected]?.querySelector("img");
    const next = predicted?.item === item && predicted.image.sizes === sizes
      ? predicted.image : preview(item, sizes);
    pending.set(target, next);
    next.fetchPriority = "high";
    target.alt = item.alt;
    target.width = item.w;
    target.height = item.h;
    if (!keepCurrent && !next.naturalWidth) {
      target.removeAttribute("srcset");
      target.src = small?.src || item.thumb;
    }
    const apply = () => {
      if (pending.get(target) !== next) return;
      target.sizes = sizes;
      if (item.srcset) target.srcset = item.srcset;
      else target.removeAttribute("srcset");
      target.src = item.preview;
      if (direction && rows.length > 2) prepare(selected + direction);
    };
    if (next.naturalWidth) return apply();
    next.decode().then(apply).catch(() => {
      if (pending.get(target) !== next || keepCurrent) return;
      target.removeAttribute("srcset");
      target.src = item.thumb;
    });
  }

  function revealFrame() {
    const frame = frames[selected];
    if (!frame) return;
    const strip = frame.parentElement;
    const x = frame.getBoundingClientRect().left - strip.getBoundingClientRect().left;
    if (x < 0 || x + frame.offsetWidth > strip.clientWidth) {
      strip.scrollLeft += x - (strip.clientWidth - frame.offsetWidth) / 2;
    }
  }

  function select(index, push = true) {
    clearTimeout(warmup);
    index = wrap(index);
    if (index === selected) return;
    const direction = index === wrap(selected + 1) ? 1 : index === wrap(selected - 1) ? -1 : 0;
    const item = rows[index];
    if (push) history.pushState(null, "", path(item.id));
    selected = index;
    $(".trail [aria-current]").textContent = $(".meta h1").textContent = $("#caption").textContent = item.title;
    $(".description").textContent = item.alt;
    $(".pixels").textContent = item.w + " × " + item.h;
    $(".format").textContent = item.format || "—";
    $(".style").textContent = item.label || "—";
    $(".display-tip span").textContent = item.fit;
    $(".display-tip span:last-child").textContent = item.clock;
    const makeLink = ({ href, label }) => {
      const link = document.createElement("a");
      link.href = href;
      link.textContent = label;
      return link;
    };
    $(".matching-guides").replaceChildren(...item.guides.map(makeLink));
    $(".topic-links").replaceChildren(...item.topics.map(makeLink));
    $(".position").textContent = (index + 1) + " / " + rows.length;
    $(".try").hidden = !item.foldable;
    $(".try").href = home + "?wallpaper=" + item.id;
    $(".original").href = big.href = download.href = window.T9_originalLink(item.full);
    download.dataset.id = item.id;
    document.dispatchEvent(new Event("wallpaperchange"));
    download.download = item.download_filename;
    $(".notice").hidden = true;
    for (const a of turns) a.href = frames[wrap(index + Number(a.dataset.turn))].href;
    for (const frame of frames) frame.removeAttribute("aria-current");
    frames[index].setAttribute("aria-current", "true");
    revealFrame();
    paint(main, item, main.sizes, false, push ? direction : 0);
    if (viewer.open) {
      zoom(false);
      paint(large, item, "100vw");
    }
    syncHead(item);
    if (!viewer.open && big.getBoundingClientRect().top < -8) {
      big.scrollIntoView({ block: "start", behavior: "instant" });
    }
  }

  const modified = e => e.metaKey || e.ctrlKey || e.shiftKey || e.altKey;
  for (const link of [...turns, ...frames]) {
    const index = () => link.dataset.turn ? wrap(selected + Number(link.dataset.turn)) : frames.indexOf(link);
    function anticipate() {
      clearTimeout(warmup);
      warmup = setTimeout(() => prepare(index()), 150);
    }
    link.addEventListener("pointerenter", e => { if (e.pointerType === "mouse") anticipate(); });
    link.addEventListener("focus", anticipate);
    link.addEventListener("pointerleave", () => clearTimeout(warmup));
    link.addEventListener("blur", () => clearTimeout(warmup));
    link.addEventListener("click", event => {
      if (modified(event)) return;
      event.preventDefault();
      select(index());
    });
  }
  revealFrame();
  window.addEventListener("popstate", () => {
    const index = indexForURL();
    if (index >= 0) select(index, false);
  });
  document.addEventListener("keydown", event => {
    if (modified(event) || rows.length < 2 || canvas.classList.contains("zoomed")) return;
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    select(selected + (event.key === "ArrowLeft" ? -1 : 1));
    if (frames.includes(document.activeElement)) frames[selected].focus({ preventScroll: true });
  });

  function zoom(on) {
    canvas.classList.toggle("zoomed", on);
    if (on) paint(large, rows[selected], "200vw", true);
    $(".zoom").setAttribute("aria-pressed", String(on));
    canvas.scrollLeft = on ? canvas.clientWidth / 2 : 0;
    canvas.scrollTop = on ? canvas.clientHeight / 2 : 0;
  }
  function toggleZoom() {
    zoom(!canvas.classList.contains("zoomed"));
  }
  if (viewer.showModal) {
    big.setAttribute("aria-haspopup", "dialog");
    big.addEventListener("click", event => {
      if (modified(event)) return;
      event.preventDefault();
      large.alt = main.alt;
      large.src = main.currentSrc || main.src;
      viewer.showModal();
      paint(large, rows[selected], "100vw", true);
    });
    $(".dismiss").addEventListener("click", () => viewer.close());
    viewer.addEventListener("close", () => {
      pending.delete(large);
      zoom(false);
      large.removeAttribute("srcset");
      large.removeAttribute("src");
    });
    $(".zoom").addEventListener("click", toggleZoom);
    canvas.addEventListener("click", toggleZoom);
  }

  if (rows.length > 1) {
    for (const surface of [big, canvas]) {
      let start;
      surface.addEventListener("touchstart", e => {
        start = e.touches.length === 1 && !canvas.classList.contains("zoomed") ? e.touches[0] : null;
      }, { passive: true });
      surface.addEventListener("touchend", e => {
        if (!start) return;
        const dx = e.changedTouches[0].clientX - start.clientX;
        const dy = e.changedTouches[0].clientY - start.clientY;
        start = null;
        if (Math.abs(dx) < Math.max(50, Math.abs(dy) * 1.5)) return;
        if (e.cancelable) e.preventDefault();
        select(selected + (dx < 0 ? 1 : -1));
      });
    }
  }

  const share = $(".share");
  if (navigator.clipboard?.writeText) {
    share.disabled = false;
    let timer;
    share.addEventListener("click", async () => {
      const url = location.origin + location.pathname;
      try {
        await navigator.clipboard.writeText(url);
        const note = $(".notice");
        note.textContent = zh ? "链接已复制" : "Link copied";
        note.hidden = false;
        clearTimeout(timer);
        timer = setTimeout(() => { if (!note.children.length) note.hidden = true; }, 2000);
      } catch {
        window.prompt(zh ? "复制壁纸链接" : "Copy wallpaper link", url);
      }
    });
  }
})();
