export const fonts = [
  ['行楷', 'Xingkai', 'STXingkaiSC-Bold'],
  ['宋体', 'Songti', 'STSongti-SC-Regular'],
  ['魏碑', 'Weibei', 'WeibeiSC-Bold'],
  ['隶变', 'Libian', 'STLibianSC-Regular'],
  ['楷体', 'Kaiti', 'STKaitiSC-Regular'],
  ['苹方', 'PingFang', 'PingFangSC-Regular']
]
export const effects = [
  ['无效果', 'Plain'],
  ['飞白', 'Dry ink'],
  ['浮雕', 'Relief'],
  ['金箔', 'Gold']
]

const probe = document.createElement('canvas')
probe.width = probe.height = 48
const probeCtx = probe.getContext('2d')
const supported = new Map()
let detectMissing = false
function family(font) {
  const name = fonts[font][2]
  return name === 'serif' || name === 'sans-serif' ? name : 'face' + font
}

// On macOS LastResort makes missing glyphs visible before the browser can silently mix faces.
function hasGlyph(char, font) {
  if (!detectMissing || /\s/.test(char)) return true
  const key = font + char
  if (!supported.has(key)) {
    function draw(family) {
      probeCtx.clearRect(0, 0, 48, 48)
      probeCtx.font = '30px ' + family
      probeCtx.fillText(char, 0, 32)
      return probe.toDataURL()
    }
    supported.set(key, draw(family(font) + ',missing') !== draw('missing'))
  }
  return supported.get(key)
}

export async function loadFonts() {
  try {
    document.fonts.add(await new FontFace('missing', 'local("LastResort")').load())
    detectMissing = true
  } catch {
    // LastResort is macOS-only. Other platforms use system font coverage.
  }
  await Promise.all(
    fonts.map(async ([, , name], i) => {
      try {
        document.fonts.add(await new FontFace('face' + i, 'local("' + name + '")').load())
      } catch {
        if (i === 1) fonts[i] = ['衬线', 'Serif', 'serif']
        else if (i === 5) fonts[i] = ['无衬线', 'Sans', 'sans-serif']
        else fonts[i][2] = null
      }
    })
  )
}

// [region center x, center y, width, height] as fractions of the cropped art.
export const ink = { box: [0.75, 0.49, 0.32, 0.64], vertical: true, font: 0, effect: 1 }
export const paper = { box: [0.75, 0.48, 0.32, 0.62], vertical: true, font: 2, effect: 2 }
export const night = { box: [0.75, 0.54, 0.35, 0.5], light: true, font: 3, effect: 3 }

export function valid(text) {
  return /^[\p{Script=Han}\p{Script=Latin}\p{N}\p{P} \n+$=~]*$/u.test(text)
}

function arrange(ctx, text, style, font, w, h) {
  const vertical = style.vertical && /^[\p{Script=Han}，。、！？；\n]+$/u.test(text)
  const [x, y, bw, bh] = style.box
  const width = w * bw,
    height = h * bh
  const segments = text.split(/\n|(?<=[，。！？；、,!?;])(?!\n|$)/u)
  const limit = vertical ? height : width
  for (let size = Math.floor(w * (vertical ? 0.061 : 0.05)); size >= w * 0.021; size -= 2) {
    ctx.font = size + 'px ' + family(font)
    const spacing = size * (vertical ? 1.42 : 1.47)
    const advance = (line) =>
      vertical
        ? Array.from(line).reduce((len, c) => len + size * (/\p{P}/u.test(c) ? 0.52 : 1.09), 0)
        : ctx.measureText(line).width
    const lines = []
    for (const segment of segments) {
      let line = ''
      for (const part of segment.match(/[A-Za-z0-9']+|./gu) || []) {
        if (line && advance(line + part) > limit) {
          lines.push(line)
          line = ''
        }
        line += part
      }
      lines.push(line)
    }
    if (
      lines.length * spacing > (vertical ? width : height) ||
      lines.some((s) => advance(s) > limit || (/^\p{P}/u.test(s) && vertical))
    )
      continue
    const runs = []
    lines.forEach((line, index) => {
      const offset = (index - (lines.length - 1) / 2) * spacing
      if (vertical) {
        let top = -advance(line) / 2
        for (const ch of line) {
          const punct = /\p{P}/u.test(ch)
          runs.push([ch, -offset + (punct ? 0.22 * size : 0), top + size * (punct ? 0.08 : 0.545)])
          top += advance(ch)
        }
      } else {
        runs.push([line, 0, offset])
      }
    })
    return { x: x * w, y: y * h, width, height, size, runs }
  }
}

// Draw once at export resolution and reuse the transparent lettering for all views.
export function lettering(text, item, font, effect, w, h) {
  if (!valid(text) || !fonts[font][2] || !Array.from(text).every((c) => hasGlyph(c, font))) return 'glyph'
  const layer = document.createElement('canvas')
  const ctx = layer.getContext('2d', { willReadFrequently: true })
  const layout = arrange(ctx, text, item, font, w, h)
  if (!layout) return 'space'
  const { width, height, x, y, size, runs } = layout
  layer.width = Math.ceil(width + size * 0.6)
  layer.height = Math.ceil(height + size * 0.6)
  ctx.translate(layer.width / 2, layer.height / 2)
  ctx.font = size + 'px ' + family(font)
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  const light = item.light
  const color = light ? '#fff4d9' : '#192c31'
  function print(fill, depth) {
    ctx.fillStyle = fill
    for (const [chars, a, b] of runs) ctx.fillText(chars, a - depth * 0.55, b + depth)
  }
  if (effect === 2) {
    ctx.shadowColor = '#25150273'
    ctx.shadowBlur = size * 0.075
    ctx.shadowOffsetY = size * 0.045
    print('#974d2a', size * 0.06)
    ctx.shadowColor = 'transparent'
    print(light ? '#ce8746' : '#ffedbe', size * 0.032)
    print(light ? '#fff6d9' : '#124d4e', 0)
  } else {
    print(color, 0)
  }
  // Use the actual ink (including relief and shadow) for hit testing and edge limits.
  const pixels = ctx.getImageData(0, 0, layer.width, layer.height)
  const data = pixels.data
  let x0 = layer.width,
    y0 = layer.height,
    x1 = 0,
    y1 = 0
  for (let i = 0; i < data.length; i += 4) {
    if (!data[i + 3]) continue
    const u = (i / 4) % layer.width,
      v = Math.floor(i / 4 / layer.width)
    x0 = Math.min(x0, u)
    y0 = Math.min(y0, v)
    x1 = Math.max(x1, u + 1)
    y1 = Math.max(y1, v + 1)
    if (effect === 1 || effect === 3) {
      const grain = ((u * 137 + v * 229 + u * v * 17) % 251) / 251
      if (effect === 1) {
        const streak =
          Math.sin(1.9 * u + 0.28 * v + 4 * Math.sin(v / 29)) + 0.55 * Math.sin(2.4 * v + 0.38 * u)
        const dry = Math.max(0, streak - 0.64) * Math.max(0, Math.sin(u * 0.09) * Math.cos(v * 0.125) + 0.3)
        data[i + 3] *= Math.max(0.1, 0.98 - dry - grain * 0.085)
      } else {
        const t =
          0.5 +
          0.3 * Math.sin((v + 0.27 * u) * 0.067) +
          0.11 * Math.sin(u / 24 + v / 60) +
          0.23 * (grain - 0.5)
        data[i] = (light ? 192 : 98) + 69 * t
        data[i + 1] = (light ? 135 : 54) + 88 * t
        data[i + 2] = (light ? 52 : 10) + 104 * t
      }
    }
  }
  if (x1 <= x0 || y1 <= y0) return 'glyph'
  if (effect === 1 || effect === 3) ctx.putImageData(pixels, 0, 0)
  const type = {
    layer,
    left: Math.round(x - layer.width / 2),
    top: Math.round(y - layer.height / 2),
    x0,
    y0,
    width: x1 - x0,
    height: y1 - y0
  }
  if (item.position) place(type, w, h, item.position)
  return type
}

export function place(type, w, h, { x, y }) {
  const edge = (center, size, total) =>
    Math.round(Math.max(total * 0.03, Math.min(total * 0.97 - size, center * total - size / 2)))
  type.left = edge(x, type.width, w) - type.x0
  type.top = edge(y, type.height, h) - type.y0
}

export function paint(canvas, photo, { w, h, type }, maxWidth = w) {
  canvas.width = Math.min(w, maxWidth)
  canvas.height = Math.round((canvas.width * h) / w)
  const ctx = canvas.getContext('2d')
  ctx.scale(canvas.width / w, canvas.height / h)
  const scale = Math.max(w / photo.width, h / photo.height)
  const dx = (photo.width * scale - w) / 2,
    dy = (photo.height * scale - h) / 2
  ctx.imageSmoothingQuality = 'high'
  ctx.drawImage(photo, -dx, -dy, w + 2 * dx, h + 2 * dy)
  if (type?.layer) ctx.drawImage(type.layer, type.left, type.top)
}
