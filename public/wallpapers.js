/* Read static page data and preserve the original file extension on download. */
(function (global) {
  function readAppData(id) {
    var node = document.getElementById(id || "app-data");
    if (!node) throw new Error("app data block is missing");
    try {
      return JSON.parse(node.textContent);
    } catch (err) {
      throw new Error("app data block is not valid JSON: " + err.message);
    }
  }

  function pathExtension(value) {
    var path = String(value || "").split(/[?#]/)[0];
    var cut = Math.max(path.lastIndexOf("/"), path.lastIndexOf("\\"));
    var base = cut >= 0 ? path.slice(cut + 1) : path;
    var dot = base.lastIndexOf(".");
    if (dot <= 0) return "";
    var ext = base.slice(dot + 1).toLowerCase();
    return /^[a-z0-9]+$/.test(ext) ? ext : "";
  }

  function declaredMatch(name, ext) {
    if (typeof name !== "string" || /[\u0000-\u001f\u007f]/.test(name)) return "";
    var trimmed = name.trim();
    if (!/^[A-Za-z0-9][A-Za-z0-9._-]*\.(webp|png|jpg|jpeg)$/i.test(trimmed)) return "";
    if (pathExtension(trimmed) !== ext) return "";
    return trimmed;
  }

  function safeStem(id) {
    var stem = String(id == null ? "" : id).replace(/[^A-Za-z0-9._-]+/g, "");
    if (!stem || stem === "." || stem === "..") return "wallpaper";
    return stem;
  }

  function downloadName(item, url) {
    var ext = pathExtension(url);
    var known = ext === "webp" || ext === "png" || ext === "jpg" || ext === "jpeg";
    var declared = known ? declaredMatch(item && item.download_filename, ext) : "";
    if (declared) return declared;
    return safeStem(item && item.id) + "." + (known ? ext : "jpg");
  }

  function src(item, kind) {
    var images = (item && item.img) || {};
    var url = images[kind] || images.full || "";
    if (!url) throw new Error("missing image url for " + (item && item.id));
    return url;
  }

  function normalize(text) {
    var value = String(text == null ? "" : text);
    if (value.normalize) value = value.normalize("NFKC");
    return value.trim().toLowerCase();
  }

  // Each term can match a different language or field in the same record.
  global.T9_galleryIndex = function (items) {
    const index = items.map(item => ({item, text: normalize(item.search)}));
    return function ({q, series, device, topic, styles = []}) {
      const terms = normalize(q).split(/\s+/).filter(Boolean);
      return index.filter(({item, text}) =>
        (!series || series === item.series) &&
        (!device || item.devices.includes(device)) &&
        (!topic || item.topics?.includes(topic)) &&
        (!styles.length || styles.includes(item.style)) &&
        terms.every(term => text.includes(term))
      ).map(entry => entry.item);
    };
  };

  global.T9_originalLink = function (url) {
    return url.startsWith("https://unfoldpaper.com/originals/") ? new URL(url).pathname : url;
  };

  global.T9_readAppData = readAppData;
  global.T9_src = src;
  global.T9_downloadName = downloadName;
  global.T9_normalize = normalize;
})(window);
