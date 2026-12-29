/* The generator supplies the initial HTML. Only the home page needs a catalogue. */
(() => {
  "use strict";

  const $ = selector => document.querySelector(selector);
  const all = selector => [...document.querySelectorAll(selector)];
  const zh = document.documentElement.lang === "zh-Hans";
  const notice = $(".notice");
  let hideNotice;

  function message(text, original) {
    clearTimeout(hideNotice);
    notice.textContent = text;
    if (original) {
      const link = document.createElement("a");
      link.href = original;
      link.target = "_blank";
      link.rel = "noopener";
      link.textContent = zh ? "打开原图" : "Open original";
      notice.append(link);
    }
    notice.hidden = false;
    hideNotice = setTimeout(() => { notice.hidden = true; }, 12000);
  }

  async function download(event) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const button = event.currentTarget;
    if (button.hasAttribute("aria-busy")) return;
    const url = button.href;
    const filename = window.T9_downloadName({
      id: button.dataset.id,
      download_filename: button.download
    }, url);
    button.setAttribute("aria-busy", "true");
    notice.hidden = true;
    try {
      const response = await fetch(url, { mode: "cors", cache: "no-store" });
      if (!response.ok) throw Error(response.status);
      const blob = await response.blob();
      if (!blob.size || !blob.type.startsWith("image/")) throw Error("Invalid image");
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = filename;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    } catch {
      message(zh ? "无法直接下载，请打开原图后保存。" :
        "Download unavailable. Open the original to save it.", url);
    } finally {
      button.removeAttribute("aria-busy");
    }
  }

  all(".download").forEach(link => link.addEventListener("click", download));
  // Let supporting browsers warm only the detail links the visitor lingers on.
  if (!$("#sequence") && HTMLScriptElement.supports?.("speculationrules") &&
      !navigator.connection?.saveData && $(".tile")) {
    const rules = document.createElement("script");
    rules.type = "speculationrules";
    rules.textContent = JSON.stringify({
      prefetch: [{ source: "document", where: { selector_matches: "a.tile, a.more" }, eagerness: "moderate" }]
    });
    document.head.append(rules);
  }
  // One key per wallpaper so two tabs saving different images never overwrite a list.
  const prefix = "unfoldpaper.saved.";
  const buttons = all(".favorite");
  const savedOnly = $(".saved-only");
  const saved = new Set();
  const idFor = button => (button.closest("article") || $(".download")).dataset.id;
  function refreshSaved() {
    saved.clear();
    for (const button of buttons) {
      const id = idFor(button);
      try {
        if (localStorage.getItem(prefix + id) === "1") saved.add(id);
      } catch { /* Storage blocked. Explain on interaction. */ }
      button.hidden = false;
      button.setAttribute("aria-pressed", String(saved.has(id)));
      if (!savedOnly && button.closest(".paging")) {
        button.setAttribute("aria-label", (zh ? "收藏 " : "Save ") + $(".meta h1").textContent);
      }
    }
    if (savedOnly) savedOnly.querySelector("span").textContent = saved.size;
  }

  function syncSaved() {
    refreshSaved();
    if (savedOnly) filterGallery();
  }
  refreshSaved();
  for (const button of buttons) button.addEventListener("click", () => {
    const key = prefix + idFor(button);
    try {
      if (button.getAttribute("aria-pressed") === "true") localStorage.removeItem(key);
      else localStorage.setItem(key, "1");
    } catch {
      message(zh ? "无法更新收藏，请允许此网站使用本地存储。" :
        "Could not update favorites. Allow site storage in this browser.");
      return;
    }
    syncSaved();
    if (button.closest("[hidden]")) savedOnly.focus();
  });
  document.addEventListener("wallpaperchange", refreshSaved);
  window.addEventListener("pageshow", e => { if (e.persisted) syncSaved(); });
  window.addEventListener("storage", e => {
    if (!e.key || e.key.startsWith(prefix)) syncSaved();
  });
  if (!$("#app-data")) return;

  const { home, items } = window.T9_readAppData();
  // Native lazy loading reaches far beyond the viewport in both directions.
  // Share one observer between the horizontal filmstrip and the vertical grid.
  function loadThumb(img) {
    img.src = img.dataset.src;
    delete img.dataset.src;
  }
  const pending = all("img[data-src]");
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        observer.unobserve(entry.target);
        loadThumb(entry.target);
      }
    }, { rootMargin: "180px" });
    pending.forEach(img => observer.observe(img));
  } else {
    pending.forEach(loadThumb);
  }
  const byId = new Map(items.map(item => [item.id, item]));
  const search = $("input[type=search]");
  const filters = all(".filters button");
  const cards = all(".results article");
  const film = $(".film");
  const thumbs = all(".film button");
  const language = $(".lang");
  const match = window.T9_galleryIndex(items);
  const device = $(".device-filter select");
  const topic = $(".topic-filter select");
  const tips = $(".suggestions");
  const clearQuery = $(".clear-query");
  const reset = $(".reset");
  const alternate = language.pathname;
  const emptyTitle = $(".empty h2").textContent;
  const emptyTip = $(".empty p").textContent;
  let onlySaved = false;
  savedOnly.hidden = false;
  savedOnly.addEventListener("click", () => {
    onlySaved = !onlySaved;
    updateURL("saved", onlySaved ? "1" : "");
    filterGallery();
  });
  let selected = 0;
  let series = "";
  let styles = [];
  let upgrade;

  function syncLanguage() {
    language.href = alternate + location.search + location.hash;
  }

  function updateURL(key, value) {
    const url = new URL(location.href);
    if (value) url.searchParams.set(key, value);
    else url.searchParams.delete(key);
    history.replaceState(null, "", url);
    syncLanguage();
  }

  function filterGallery() {
    const q = search.value.trim();
    const matches = match({ q, series, device: device.value, topic: topic.value, styles });
    const visible = new Set(matches.filter(item => !onlySaved || saved.has(item.id)).map(item => item.id));
    savedOnly.setAttribute("aria-pressed", String(onlySaved));
    for (const card of cards) card.hidden = !visible.has(card.dataset.id);
    const ratio = device.selectedOptions[0]?.dataset.ratio;
    $(".results").style.setProperty("--crop", ratio || "");
    filters.forEach(button => button.setAttribute("aria-pressed",
      String(button.dataset.filter === series && !styles.length)));
    const count = visible.size;
    const active = onlySaved || Boolean(q || device.value || topic.value || series || styles.length);
    const summary = zh ? `共 ${count} 张` : `${count} ${count === 1 ? "result" : "results"}`;
    const labels = styles.map(style => items.find(item => item.style === style).label);
    $(".count").textContent = [summary, ...labels].join(" · ");
    $(".empty").hidden = count !== 0;
    const noneSaved = onlySaved && !saved.size;
    $(".empty h2").textContent = noneSaved ? (zh ? "还没有收藏" : "No saved wallpapers yet") : emptyTitle;
    $(".empty p").textContent = noneSaved ? (zh ? "点按壁纸上的爱心，收藏到当前浏览器。" :
      "Tap the heart on a wallpaper to save it in this browser.") : emptyTip;
    clearQuery.hidden = !search.value;
    tips.hidden = Boolean(search.value) || document.activeElement !== search;
    reset.hidden = !active;
    const browse = $(".result-bar .styles-link");
    if (browse) browse.hidden = active;
  }

  function applyQuery() {
    updateURL("q", search.value.trim());
    filterGallery();
  }

  function chooseSeries(value) {
    series = value;
    styles = [];
    updateURL("style", "");
    updateURL("series", series);
    filterGallery();
  }

  function resetGallery() {
    onlySaved = false;
    updateURL("saved", "");
    search.value = "";
    device.value = "";
    topic.value = "";
    updateURL("topic", "");
    updateURL("q", "");
    updateURL("device", "");
    chooseSeries("");
    // Return to All without opening the suggestions over the filters.
    filters[0].focus();
  }

  function setQuery(value) {
    search.value = value;
    applyQuery();
    search.focus();
  }

  filters.forEach(button => button.addEventListener("click", () => chooseSeries(button.dataset.filter)));
  all(".suggestions button").forEach(button => button.addEventListener("click", () => setQuery(button.textContent)));
  clearQuery.addEventListener("click", () => setQuery(""));
  reset.addEventListener("click", resetGallery);
  $(".empty button").addEventListener("click", resetGallery);
  topic.addEventListener("change", () => {
    updateURL("topic", topic.value);
    filterGallery();
  });
  device.addEventListener("change", () => {
    updateURL("device", device.value);
    filterGallery();
  });
  search.addEventListener("focus", () => { tips.hidden = Boolean(search.value); });
  // Keep the row stable through pointerdown → blur → click, including touch.
  document.addEventListener("click", e => {
    if (!e.target.closest(".query") && document.activeElement !== search) tips.hidden = true;
  });
  document.addEventListener("focusin", e => {
    if (!e.target.closest(".query") && e.target.matches(":focus-visible")) tips.hidden = true;
  });
  search.addEventListener("input", e => { if (!e.isComposing) applyQuery(); });
  search.addEventListener("compositionend", applyQuery);
  search.addEventListener("keydown", e => {
    if (e.isComposing || e.key !== "Escape") return;
    e.preventDefault();
    if (search.value) setQuery("");
    else { tips.hidden = true; search.blur(); }
  });
  const density = all(".density button");
  density.forEach((button, index) => button.addEventListener("click", () => {
    $(".results").classList.toggle("compact", index === 1);
    density.forEach(b => b.setAttribute("aria-pressed", String(b === button)));
  }));

  function showThumb(image, item) {
    // The initial srcset belongs only to the first wallpaper.
    image.src = item.img.thumb;
    image.removeAttribute("srcset");
  }

  function preview(index, write = true) {
    selected = (index + thumbs.length) % thumbs.length;
    const thumb = thumbs[selected];
    const item = byId.get(thumb.dataset.id);
    thumbs.forEach(b => b.setAttribute("aria-pressed", String(b === thumb)));
    if (thumb.offsetLeft < film.scrollLeft ||
        thumb.offsetLeft + thumb.offsetWidth > film.scrollLeft + film.clientWidth) {
      film.scrollLeft = thumb.offsetLeft - (film.clientWidth - thumb.offsetWidth) / 2;
    }
    $(".stripTitle span").textContent = (selected + 1) + " / " + thumbs.length;
    $(".copy h2").textContent = item.title;
    $(".copy p span").textContent = item.w + " × " + item.h;
    $(".series span").textContent = item.collection || (zh ? "全部壁纸" : "All wallpapers");
    $(".series").href = item.series ? home + "series/" + item.series + "/" : "#library";
    $(".more").href = home + "w/" + item.id + "/";
    const link = $(".download");
    link.dataset.id = item.id;
    link.href = window.T9_originalLink(window.T9_src(item, "full"));
    link.download = item.download_filename;
    $(".perspective").setAttribute("aria-label", item.alt);
    const url = window.T9_src(item, "preview");
    const images = all(".screen img");
    for (const screen of all(".screen")) {
      screen.classList.toggle("dark", item.darkClock);
      screen.querySelector("img").alt = item.alt;
    }
    // Use the filmstrip image immediately while the user scrubs through large files.
    clearTimeout(upgrade);
    // Local previews have root-relative URLs. The src property resolves them
    // to absolute URLs, which would restart the initial image on every load.
    if (images[0].getAttribute("src") !== url) {
      images.forEach(image => showThumb(image, item));
      if (item.img.thumb !== url) {
        upgrade = setTimeout(() => {
          images.forEach(image => { image.src = url; });
        }, 160);
      }
    }
    notice.hidden = true;
    if (write) updateURL("wallpaper", item.id);
  }

  function clock() {
    const now = new Date();
    const date = now.toLocaleDateString(zh ? "zh-CN" : "en-US",
      { weekday: "long", month: "long", day: "numeric" });
    const time = now.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
    all(".clock small").forEach(el => { el.textContent = date; });
    all(".clock span").forEach(el => { el.textContent = time; });
    setTimeout(clock, 60000 - (Date.now() % 60000));
  }

  function bindStudio() {
    clock();
    const phone = $(".phone");
    const slider = $("input[type=range]");
    function fold() {
      const angle = Number(slider.value);
      phone.style.setProperty("--angle", angle + "deg");
      // Counteract the apparent growth of the front edges as they move toward the viewer.
      phone.style.transform = "scale(" + (1 - Math.sin(angle * Math.PI / 180) * phone.offsetWidth / 3400) + ")";
    }
    slider.addEventListener("input", fold);
    window.addEventListener("resize", fold);
    fold();
    const modes = all(".switch [data-mode]");
    modes.forEach(button => button.addEventListener("click", () => {
      phone.dataset.mode = button.dataset.mode;
      modes.forEach(b => b.setAttribute("aria-pressed", String(b === button)));
    }));
    thumbs.forEach((button, index) => button.addEventListener("click", () => preview(index)));
    all("[data-step]").forEach(b => b.addEventListener("click", () => preview(selected + Number(b.dataset.step))));
    all(".screen img").forEach(image => {
      function fallback() {
        const item = byId.get(thumbs[selected].dataset.id);
        if (image.getAttribute("src") !== item.img.thumb) showThumb(image, item);
        else message(zh ? "图片加载失败，请稍后重试。" : "Image unavailable. Please try again later.");
      }
      image.addEventListener("error", fallback);
      if (image.complete && !image.naturalWidth) fallback();
    });
  }

  document.addEventListener("keydown", e => {
    if (e.isComposing || e.target.matches("input, select, textarea") || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === "/") {
      e.preventDefault();
      search.focus();
    }
    if (film && film.getBoundingClientRect().bottom > 0 &&
        (e.key === "ArrowLeft" || e.key === "ArrowRight")) {
      e.preventDefault();
      preview(selected + (e.key === "ArrowLeft" ? -1 : 1));
      if (film.contains(document.activeElement)) thumbs[selected].focus({ preventScroll: true });
    }
  });

  function restore() {
    const params = new URLSearchParams(location.search);
    onlySaved = params.get("saved") === "1";
    search.value = (params.get("q") || "").slice(0, 200);
    device.value = Array.from(device.options).find(option => option.value === params.get("device"))?.value || "";
    topic.value = Array.from(topic.options).find(option => option.value === params.get("topic"))?.value || "";
    series = filters.find(b => b.dataset.filter === params.get("series"))?.dataset.filter || "";
    styles = params.getAll("style").flatMap(s => s.split(",")).filter(s => items.some(i => i.style === s));
    filterGallery();
    if (film) {
      const index = thumbs.findIndex(b => b.dataset.id === params.get("wallpaper"));
      preview(Math.max(0, index), false);
    }
    syncLanguage();
  }

  document.documentElement.classList.add("ready");
  restore();
  if (film) bindStudio();
  window.addEventListener("popstate", restore);
  window.addEventListener("hashchange", syncLanguage);
  if (!location.hash && !new URLSearchParams(location.search).has("wallpaper") &&
      (onlySaved || search.value || device.value || topic.value || styles.length || series)) $("#library").scrollIntoView();
})();
