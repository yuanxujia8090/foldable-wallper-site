// Public search contract. Use the generated catalogues and the same code as the page.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const root = path.join(__dirname, "..", "public");
const win = {};
new Function("window", fs.readFileSync(path.join(root, "wallpapers.js"), "utf8"))(win);
const read = route => fs.readFileSync(path.join(root, route, "index.html"), "utf8");
const catalogue = route => JSON.parse(read(route).match(/id="app-data">(.*?)<\/script>/s)[1]).items;
const en = catalogue(""), zh = catalogue("zh");
assert(en.length && en.length === zh.length);
assert.deepEqual(en.map(i => [i.id, i.search, i.devices]), zh.map(i => [i.id, i.search, i.devices]));

// Keep matching rules testable when a particular wallpaper leaves the catalogue.
const sample = win.T9_galleryIndex([
  {id:"a", search:"松 forest mist", devices:["fold"], series:"mist"},
  {id:"b", search:"mist", devices:[], series:"mist"},
  {id:"c", search:"松", devices:["fold"], series:"paper"}
]);
assert.deepEqual(sample({q:"ｍＩＳＴ   松"}).map(i => i.id), ["a"]);
assert.deepEqual(sample({q:"松 mist", series:"paper"}), []);
assert.deepEqual(sample({q:"mist", device:"fold", series:"mist"}).map(i => i.id), ["a"]);

for (const [lang, items] of [["", en], ["zh", zh]]) {
  const index = win.T9_galleryIndex(items);
  const results = (q, extra) => index({q, ...extra}).map(i => i.id).sort();
  assert.deepEqual(results("   "), items.map(i => i.id).sort());
  assert.deepEqual(results("zz-no-such-word-03498"), []);
  assert.deepEqual(results("ｍＩＳＴ   松"), results("松 mist"));
  const suggestions = read(lang).match(/class="suggestions"[^>]*>(.*?)<\/div>/s)[1];
  for (const [, word] of suggestions.matchAll(/<button>([^<]+)<\/button>/g)) {
    assert(results(word).length, `No results for suggested search: ${word}`);
  }
  assert.deepEqual(results("", {styles:["dark"]}), items.filter(i => i.style === "dark").map(i => i.id).sort());
  for (const topic of new Set(items.flatMap(i=>i.topics))) {
    const ids = Array.from(read(path.join(lang,"styles",topic)).matchAll(/<article data-id="([^"]+)"/g), m=>m[1]).sort();
    assert.deepEqual(results("",{topic}),ids);
    const normal=results("山 mist",{series:"mist",device:"iphone-duo"});
    assert.deepEqual(results("山 mist",{topic,series:"mist",device:"iphone-duo"}),normal.filter(id=>ids.includes(id)));
  }
  const devices = JSON.parse(fs.readFileSync(path.join(root, "config/devices.json"), "utf8"));
  for (const [slug, d] of Object.entries(devices)) {
    const expected = Array.from(read(path.join(lang, "devices", slug)).matchAll(/<article data-id="([^"]+)"/g), m => m[1]).sort();
    assert(expected.length);
    assert.deepEqual(results("", {device:slug}), expected);
    assert.deepEqual(results(d.name), expected);
    assert.deepEqual(results("paper", {device:slug, series:"paper"}), expected.filter(id => items.find(i => i.id === id).series === "paper"));
  }
}
console.log("PASS bilingual multi-term search + series, styles and device pages");
