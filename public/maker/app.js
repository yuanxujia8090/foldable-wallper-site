import { setup, updateActions } from './account.js'
import { fonts, effects, loadFonts, ink, paper, night, valid, lettering, paint, place } from './render.js'

const $ = (id) => document.getElementById(id)
const sample = '行到水穷处，坐看云起时'
const tags = {
  water: /水|湖|海|潮|河|波|溪|雨|江|water|lake|wave|sea\b|ocean|river|rain/,
  cloud: /云|雾|烟|风|cloud|mist|fog|wind/,
  pine: /松|林|木|树|pine|tree|forest/,
  mountain: /山|岭|峰|岳|mountain|hill|peak/,
  sun: /太阳|日|暮|夕|晚霞|落霞|黄昏|sun|dusk|twilight/,
  moon: /月|夜|星|梦|moon|night|star|dream/,
  snow: /雪|寒|冬|snow|winter|cold/,
  still: /静|远|淡|空|自由|安宁|温柔|quiet|calm|still|peace|free/,
  dark: /黑|暗|深|孤|沉|dark|black|alone/,
  gold: /金|光|希望|暖|gold|light|hope|warm/
}
let en = document.documentElement.lang === 'en',
  devices,
  catalog,
  results = [],
  offset = 0,
  active,
  ai,
  manualFont,
  manualEffect
let loading = false,
  saving = false,
  timer,
  refresh = 0
const local = (zh, english) => (en ? english : zh)
const label = (item) => (en ? item.en : item.title)
const lengthOf = (text) => Array.from(text).length
const quote = () => $('quote').value
const device = () => devices[$('device').value]
const font = (item) => manualFont ?? (fonts[item.font][2] ? item.font : 1)
const effect = (item) => manualEffect ?? item.effect
const visible = () => results.slice(offset, offset + 3)

function toast(zh, english) {
  $('status').textContent = local(zh, english)
  clearTimeout(timer)
  timer = setTimeout(() => ($('status').textContent = ''), 5500)
}

function rank() {
  const pool = catalog.filter((i) => i.devices.includes($('device').value))
  const filter = $('filter').value
  $('message').textContent = ''
  if (filter !== 'match') return filter === 'all' ? pool : pool.filter((i) => i.group === filter)
  const text = (quote().trim().slice(0, 96) || sample).normalize('NFKC').toLowerCase()
  const score = (i) =>
    i.tags.reduce(
      (n, key) => n + (tags[key].test(text) ? (['dark', 'still', 'gold'].includes(key) ? 1 : 10) : 0),
      0
    )
  const top = pool.filter(score).sort((a, b) => score(b) - score(a))
  if (!top.length) {
    $('message').textContent = local(
      '没有匹配的意象，可以从这些背景里手选。',
      'No matching imagery. Choose a background below.'
    )
    return pool
  }
  const groups = new Set()
  const first = top
    .filter((i) => {
      if (groups.has(i.group)) return false
      groups.add(i.group)
      return true
    })
    .slice(0, 3)
  return [...first, ...top.filter((i) => !first.includes(i))]
}

function pressed(el, on) {
  el.setAttribute('aria-pressed', String(on))
}
function options(container, items, select) {
  $(container).replaceChildren(
    ...items.map(([zh, english, name], i) => {
      const button = document.createElement('button')
      if (container === 'fonts') {
        const glyph = document.createElement('b')
        glyph.style.fontFamily = name === 'serif' || name === 'sans-serif' ? name : 'face' + i
        glyph.textContent = '云起'
        glyph.setAttribute('aria-hidden', 'true')
        button.append(glyph)
        button.disabled = !name
        if (!name) button.title = local('本机未安装', 'Font unavailable')
      }
      button.append(local(zh, english))
      button.onclick = () => {
        select(i)
        render()
      }
      return button
    })
  )
}

function language() {
  document.documentElement.lang = en ? 'en' : 'zh-CN'
  document.title = local('一句话壁纸', 'Quote wallpaper') + ' · Unfold Paper'
  $('language').textContent = en ? '中文' : 'EN'
  for (const el of document.querySelectorAll('[data-en]')) {
    el.dataset.zh ??= el.textContent
    el.textContent = en ? el.dataset.en : el.dataset.zh
  }
  updateActions()
  options('fonts', fonts, (i) => (manualFont = i))
  options('effects', effects, (i) => (manualEffect = i))
}

async function load(item, primary) {
  if (item.photo) return
  const pic = new Image()
  if (primary) pic.fetchPriority = 'high'
  pic.src = item.preview
  await pic.decode()
  item.photo = pic
}

function choose(item) {
  active = item
  render()
}

async function show(group, keep) {
  const stamp = ++refresh
  clearTimeout(thumbnailTimer)
  $('choices').removeAttribute('aria-busy')
  loading = true
  handle.hidden = true
  $('save').disabled = true
  $('custom').disabled = true
  offset = group
  results = rank()
  if (offset >= results.length) offset = 0
  const items = visible()
  const primary = keep && (keep === ai || items.includes(keep)) ? keep : items[0]
  $('next').disabled = results.length <= 3
  $('choices').replaceChildren(
    ...items.map((item) => {
      const button = document.createElement('button')
      button.disabled = true
      item.canvas = document.createElement('canvas')
      item.canvas.width = 440
      item.canvas.height = Math.round(440 * device().height / device().width)
      const title = document.createElement('span')
      title.textContent = label(item)
      const reason = document.createElement('small')
      reason.textContent = local(...item.reason)
      button.append(item.canvas, title, reason)
      button.onclick = () => choose(item)
      return button
    })
  )
  const pending = items.map(async (item, i) => {
    const button = $('choices').children[i]
    try {
      await load(item, item === primary)
    } catch {
      button.lastChild.textContent = local('预览不可用', 'Preview unavailable')
      return
    }
    if (stamp !== refresh) return
    if (!loading) {
      button.disabled = false
      paint(item.canvas, item.photo, compose(item), 440)
    }
  })
  // Keep ranking stable even if another suggestion decodes first.
  if (primary && !primary.photo) await pending[items.indexOf(primary)]
  if (!primary?.photo) await Promise.all(pending)
  if (stamp !== refresh) return
  loading = false
  choose(primary?.photo ? primary : items.find(i => i.photo))
}

function compose(item) {
  const { width, height } = device()
  const ratio = item === ai ? Math.min(1, item.photo.width / width, item.photo.height / height) : 1
  const w = Math.floor(width * ratio),
    h = Math.floor(height * ratio)
  const type =
    lengthOf(quote()) > 48
      ? 'long'
      : lettering(quote().trim() ? quote() : sample, item, font(item), effect(item), w, h)
  return { w, h, type }
}

const handle = $('moveText')
let current, drag

function center() {
  const { w, h, type } = current
  return { x: (type.left + type.x0 + type.width / 2) / w, y: (type.top + type.y0 + type.height / 2) / h }
}

function positionHandle() {
  const { w, h, type } = current
  const { x, y } = center()
  const width = type.width / w,
    height = type.height / h
  Object.assign(handle.style, {
    left: x * 100 + '%',
    top: y * 100 + '%',
    width: 'calc(' + width * 100 + '% + 16px)',
    height: 'calc(' + height * 100 + '% + 16px)'
  })
  $('resetPosition').disabled = !active.position
  const fold = Math.abs(x - 0.5) < width / 2 + 0.015
  const clock = Math.abs(x - 0.5) < width / 2 + 0.11 && y - height / 2 < 0.2 && y + height / 2 > 0.06
  const hint = $('moveHint')
  hint.classList.toggle('warning', fold || clock)
  hint.textContent = clock
    ? local('文字可能被锁屏时钟遮挡', 'Text may overlap the clock')
    : fold
      ? local('文字靠近折痕', 'Text near the fold')
      : local('拖动文字调整位置，方向键微调', 'Drag text or use arrow keys')
}

// Only move the rendered layer while dragging. Font measurement and effects stay unchanged.
function moveTo(position) {
  place(current.type, current.w, current.h, position)
  active.position = center()
  paint($('preview'), active.photo, current, 1440)
  if (active.canvas?.isConnected) paint(active.canvas, active.photo, current, 440)
  positionHandle()
}

handle.onpointerdown = (e) => {
  if (!e.isPrimary || e.button !== 0 || handle.hidden) return
  handle.setPointerCapture(e.pointerId)
  handle.classList.add('moving')
  drag = { id: e.pointerId, layout: current, origin: center(), x: e.clientX, y: e.clientY }
}
handle.onpointermove = (e) => {
  if (drag?.id !== e.pointerId || drag.layout !== current || handle.hidden) return
  const frame = $('preview').getBoundingClientRect()
  moveTo({
    x: drag.origin.x + (e.clientX - drag.x) / frame.width,
    y: drag.origin.y + (e.clientY - drag.y) / frame.height
  })
}
handle.onlostpointercapture = () => {
  handle.classList.remove('moving')
  drag = null
}
handle.onkeydown = (e) => {
  if (e.key === 'Home') {
    e.preventDefault()
    $('resetPosition').click()
    return
  }
  const delta = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]
  if (!delta) return
  e.preventDefault()
  const step = e.shiftKey ? 10 : 1
  const { x, y } = center()
  moveTo({ x: x + (delta[0] * step) / current.w, y: y + (delta[1] * step) / current.h })
}
$('resetPosition').onclick = () => {
  delete active.position
  render()
}

let thumbnailTimer

function updateSave() {
  $('saveText').textContent = saving ? local('正在合成…', 'Preparing…') : local('下载 PNG', 'Save PNG')
  $('save').disabled = saving || loading || !active || !quote().trim() || !current?.type?.layer
}

function render(typing = false) {
  clearTimeout(thumbnailTimer)
  const empty = !quote().trim()
  const count = lengthOf(quote())
  $('count').textContent = count + ' / 48'
  $('match').disabled = empty || count > 48 || loading
  $('custom').disabled = empty || count > 48 || !valid(quote())
  $('save').disabled = true
  if (loading) return
  $('error').textContent = ''
  $('resolution').textContent = ''
  $('size').textContent = ''
  $('resetPosition').disabled = true
  $('moveHint').textContent = ''
  if (!active) {
    handle.hidden = true
    $('preview').width = $('preview').width
    $('error').textContent = local(
      '预览不可用，请重试或更换背景。',
      'Preview unavailable. Retry or choose another background.'
    )
    return
  }
  const selected = compose(active)
  const { w, h, type } = selected
  current = selected
  handle.hidden = !type?.layer
  if (!handle.hidden) {
    handle.setAttribute('aria-label', local('移动文字，Home 键复原', 'Move text, Home to reset'))
    positionHandle()
  }
  for (const [id, value] of [
    ['fonts', font(active)],
    ['effects', effect(active)]
  ]) {
    Array.from($(id).children).forEach((button, i) => pressed(button, i === value))
  }
  $('frame').classList.toggle('dark', active.darkClock)
  $('preview').setAttribute('aria-label', label(active) + ' · ' + (empty ? sample : quote()))
  paint($('preview'), active.photo, selected, 1440)
  // Keep the main preview live. Recompose the other suggestions after a burst of input.
  function thumbnails() {
    visible().forEach((item, i) => {
      const button = $('choices').children[i]
      button.disabled = !item.photo
      pressed(button, item === active)
      if (item.photo) paint(item.canvas, item.photo, item === active ? selected : compose(item), 440)
    })
    $('choices').removeAttribute('aria-busy')
  }
  if (typing) {
    $('choices').setAttribute('aria-busy', 'true')
    thumbnailTimer = setTimeout(thumbnails, 120)
  } else thumbnails()
  pressed($('aiResult'), active === ai)
  if (active === ai && (w < device().width || h < device().height))
    $('resolution').textContent = local(
      '定制图按原始像素裁切，低于机型分辨率。',
      'Custom image cropped at native size, below device resolution.'
    )
  if (type === 'long')
    $('error').textContent = local('请将句子缩短到 48 字以内。', 'Please shorten the quote to 48 characters.')
  if (type === 'glyph')
    $('error').textContent = local(
      '字体不可用或有不支持的字符，请换字体或使用中英文短句。',
      'Font or character unavailable. Try another font or plain text.'
    )
  if (type === 'space')
    $('error').textContent = local(
      '这张图放不下整句，请换图或缩短句子。',
      'Text does not fit. Try another image or fewer words.'
    )
  $('size').textContent = w + ' × ' + h
  updateSave()
}

async function save() {
  if (!active || !current?.type?.layer || loading || saving || !quote().trim()) return
  // Snapshot the position in case the user drags the lettering while the original downloads.
  const item = active,
    layout = { ...current, type: { ...current.type } }
  saving = true
  updateSave()
  try {
    let photo = item.photo
    if (item !== ai) {
      photo = new Image()
      photo.crossOrigin = 'anonymous'
      photo.src =
        item.full.startsWith('/') || location.hostname === 'unfoldpaper.com'
          ? item.full
          : '/api/original/' + item.id
      try {
        await photo.decode()
      } catch {
        if (item.full.startsWith('/')) throw Error()
        photo.src = item.full
        await photo.decode()
      }
      if (
        photo.width !== item.w ||
        photo.height !== item.h ||
        photo.width < layout.w ||
        photo.height < layout.h
      )
        throw Error()
    }
    const canvas = document.createElement('canvas')
    paint(canvas, photo, layout)
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'))
    if (!blob || !blob.size) throw Error()
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = 'unfold-paper-' + layout.w + 'x' + layout.h + '.png'
    if (!('download' in link)) location.assign(link.href)
    else link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 60000)
  } catch {
    toast(
      '无法读取高清原图或合成 PNG，请重试或换图。',
      'Original or PNG unavailable. Retry or choose another image.'
    )
  } finally {
    saving = false
    updateSave()
  }
}

async function useArt(job) {
  const photo = new Image()
  photo.src = '/api/art/' + job.id
  await photo.decode()
  ai = {
    ...{ ink, paper, night }[job.style],
    photo,
    darkClock: job.style !== 'night',
    title: '我的定制',
    en: 'My art'
  }
  $('aiResult').hidden = false
  choose(ai)
}

function clearArt() {
  const selected = active === ai
  ai = null
  $('aiResult').hidden = true
  if (selected) choose(visible().find((item) => item.photo))
}

async function start() {
  const [data] = await Promise.all([fetch('/maker/catalog.json').then(r => r.json()), loadFonts()])
  devices = data.devices
  for (const [value, d] of Object.entries(devices)) $('device').add(new Option(d.name, value))
  $('device').value = 'galaxy-z-fold8'
  catalog = data.items
  language()
  await show(0)
  setup({ art: useArt, clear: clearArt, toast })
  $('language').onclick = (e) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey) return
    e.preventDefault()
    en = !en
    history.replaceState(null, '', en ? '/maker/' : '/zh/maker/')
    $('language').href = en ? '/zh/maker/' : '/maker/'
    document.querySelector('header strong a').href = en ? '/' : '/zh/'
    document.querySelector('.privacy').href = en ? '/privacy/' : '/zh/privacy/'
    language()
    show(offset, active)
  }
  $('device').onchange = () => {
    const keep = active === ai || active?.devices.includes($('device').value)
    if (!keep)
      toast(
        '原背景不适配这款机型，已重新选图。',
        'Previous image unavailable for this device. Showing alternatives.'
      )
    const ranked = rank()
    const pos = ranked.indexOf(active)
    show(pos < 0 ? 0 : Math.floor(pos / 3) * 3, keep ? active : null)
  }
  $('filter').onchange = () => show(0)
  $('next').onclick = () => show(offset + 3)
  $('reset').onclick = () => {
    manualFont = manualEffect = undefined
    render()
  }
  $('match').onclick = () => {
    $('filter').value = 'match'
    show(0)
  }
  $('example').onclick = () => {
    $('quote').value = sample
    $('match').onclick()
  }
  $('quote').oninput = () => render(true)
  for (const id of ['clean', 'lock'])
    $(id).onclick = () => {
      $('frame').classList.toggle('locked', id === 'lock')
      pressed($('clean'), id === 'clean')
      pressed($('lock'), id === 'lock')
    }
  $('save').onclick = save
  $('aiResult').onclick = () => {
    if (!quote().trim()) $('quote').value = sample
    choose(ai)
  }
}
start().catch(() => {
  $('error').textContent = '无法载入图库。请刷新重试。 / Could not load the gallery. Please reload.'
})
