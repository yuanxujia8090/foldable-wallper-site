// Compare two public/ trees from fresh, isolated browser contexts. No credentials or external API.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const http = require('node:http')
const { createHash } = require('node:crypto')
const { gzipSync } = require('node:zlib')

const roots = process.argv.slice(2).map(root => fs.realpathSync(root))
const pages = ['/zh/maker/', '/zh/', '/zh/devices/galaxy-z-fold8/']
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css',
  '.json': 'application/json', '.svg': 'image/svg+xml', '.webp': 'image/webp' }
const assets = new Map()
function serve(root) {
  return http.createServer((req, res) => {
    const url = new URL(req.url, 'http://localhost').pathname
    if (url === '/api/account') {
      res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' })
      return res.end('{"enabled":false,"test":false,"demo":false,"generation":false,"pack":null,"siteKey":null}')
    }
    const file = path.join(root, url, url.endsWith('/') ? 'index.html' : '')
    const ext = path.extname(file)
    if (!types[ext] || !fs.existsSync(file) || !fs.realpathSync(file).startsWith(root + path.sep)) {
      res.writeHead(404)
      return res.end()
    }
    if (!assets.has(file)) {
      const data = fs.readFileSync(file)
      assets.set(file, ext === '.webp' ? data : gzipSync(data))
    }
    const data = assets.get(file)
    res.setHeader('Content-Type', types[ext])
    if (ext !== '.webp') res.setHeader('Content-Encoding', 'gzip')
    res.setHeader('Content-Length', data.length)
    res.end(data)
  }).listen(0, '127.0.0.1')
}

async function visit(browser, origin, route) {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true })
  const cdp = await page.context().newCDPSession(page)
  const failures = []
  page.on('pageerror', error => failures.push(error.message))
  page.on('response', r => { if (!r.ok() && r.status() !== 304) failures.push([r.status(), r.url()]) })
  page.on('requestfailed', r => failures.push([r.failure().errorText, r.url()]))
  try {
    await cdp.send('Network.enable')
    await cdp.send('Network.emulateNetworkConditions', {
      offline: false, latency: 100, downloadThroughput: 500000, uploadThroughput: 125000, connectionType: 'cellular4g'
    })
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 })
    await page.addInitScript(() => {
      window.metrics = { cls: 0, blocking: 0 }
      for (const [type, take] of Object.entries({
        'largest-contentful-paint': e => { metrics.lcp = Math.round(e.startTime) },
        'layout-shift': e => { if (!e.hadRecentInput) metrics.cls += e.value },
        longtask: e => { metrics.blocking += e.duration - 50 }
      })) new PerformanceObserver(list => list.getEntries().forEach(take)).observe({type, buffered: true})
      const check = () => {
        const img = document.querySelector('.screen img, .device-screen img')
        if (img?.naturalWidth || document.querySelector('#moveText:not([hidden])')) metrics.ready = Math.round(performance.now())
        else requestAnimationFrame(check)
      }
      requestAnimationFrame(check)
    })
    await page.goto(origin + route, { waitUntil: 'networkidle' })
    await page.waitForFunction(() => window.metrics.ready, null, { timeout: 5000 })
    const result = await page.evaluate(() => {
      const requests = [...performance.getEntriesByType('navigation'), ...performance.getEntriesByType('resource')]
      return { ...metrics, cls: +metrics.cls.toFixed(4), requests: requests.length,
        bytes: requests.reduce((sum,e) => sum + e.encodedBodySize,0), images: requests.filter(e => e.name.endsWith('.webp')).length }
    })
    if (route.includes('maker')) {
      assert.equal(await page.locator('#choices button:enabled').count(), 3)
      assert(await page.locator('#account').isHidden())
      const line = '行到水穷处，坐看云起时'
      await page.focus('#quote')
      const start = await page.evaluate(() => performance.now())
      for (const char of line) await page.keyboard.insertText(char)
      await page.waitForFunction(text => document.querySelector('#preview').getAttribute('aria-label').endsWith(text) &&
        !document.querySelector('#save').disabled, line, { timeout: 3000 })
      result.input = await page.evaluate(t => Math.round(performance.now() - t), start)
      await page.waitForFunction(() => !document.querySelector('#choices[aria-busy=true]'))
      result.settled = await page.evaluate(t => Math.round(performance.now() - t), start)
      const pixels = await page.locator('#preview, #choices canvas').evaluateAll(list => list.map(c => c.toDataURL()))
      assert.equal(pixels.length, 4)
      result.hash = createHash('sha256').update(pixels.join()).digest('hex').slice(0, 12)
      result.image = await page.locator('#choices [aria-pressed=true] span').textContent()
    } else {
      const hero = page.locator('.screen img,.device-screen img').first()
      result.image = await hero.evaluate(i => new URL(i.currentSrc).pathname)
    }
    assert.deepEqual(failures, [])
    return result
  } finally {
    await page.close()
  }
}

async function main() {
  assert(roots.length && roots.every(r => path.basename(r) === 'public'), 'Pass the public/ directories to compare')
  const browser = await chromium.launch({ channel: 'chrome' })
  const servers = roots.map(serve)
  try {
    await Promise.all(servers.map(s => require('node:events').once(s, 'listening')))
    const count = Number(process.env.RUNS || 5)
    console.error('Chrome', browser.version(), 'runs per tree', count, '+ one warmup per page')
    for (const route of pages) {
      for (let round = 0; round <= count; round++) {
        for (const [side, server] of servers.entries()) {
          const origin = 'http://127.0.0.1:' + server.address().port
          const metrics = await visit(browser, origin, route)
          if (round) console.log(JSON.stringify({route,round,side,...metrics}))
        }
      }
    }
  } finally {
    servers.forEach(s => s.close())
    await browser.close()
  }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
