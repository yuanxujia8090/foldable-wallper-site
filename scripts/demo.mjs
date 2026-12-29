import { original } from '../backend/original.mjs'
// Only imported by the developer command. No real credentials, email, AI calls or payments.
import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import { extname, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'
import { localDB } from './local-db.mjs'
import { store, requireThat } from '../backend/store.mjs'
import { api } from '../backend/api.mjs'
import { generate } from '../backend/providers.mjs'

const publicDir = fileURLToPath(new URL('../public/', import.meta.url))
const types = {
  '.js': 'text/javascript',
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
  '.webp': 'image/webp',
  '.png': 'image/png',
  '.xml': 'application/xml',
  '.txt': 'text/plain'
}
async function asset(url) {
  const path = resolve(publicDir, '.' + url.pathname + (url.pathname.endsWith('/') ? 'index.html' : ''))
  const mime = types[extname(path)]
  if (!path.startsWith(publicDir) || !mime || path.includes(sep + '.'))
    return new Response(null, { status: 404 })
  return new Response(await readFile(path), { headers: { 'Content-Type': mime } })
}
const pg = await localDB()
const db = store(pg.connect)
const media = new Map(),
  orders = new Map()
const services = {
  db,
  enabled: true,
  test: true,
  demo: true,
  imagesOn: true,
  checkoutOn: true,
  budget: { cost: 10, day: 1000, month: 5000 },
  pack: { amount: 299, currency: 'usd', credits: 5 },
  challenge: async () => {},
  send: async (email) => requireThat(email.endsWith('@example.test'), 'auth_failed', 403),
  verify: async (email, otp) => {
    requireThat(email.endsWith('@example.test') && otp === '123456', 'auth_failed', 403)
    return { id: email, email, emailVerified: true }
  },
  payment: () => ({
    checkout: async (order, email, back) => {
      orders.set(order.id, { ...order, back })
      return origin + '/demo-pay/' + order.id
    }
  }),
  images: { put: (id, body, meta) => media.set(id, { body, ...meta }), get: (id) => media.get(id) },
  generate: (quote, style) =>
    generate({ APP_MODE: 'test', ASSETS: { fetch: asset }, SITE_ORIGIN: origin }, quote, style)
}
async function route(request) {
  const url = new URL(request.url)
  if (url.pathname.startsWith('/api/original/')) return original(url, { fetch: asset })
  if (url.pathname.startsWith('/api/')) return api(request, services, origin)
  if (url.pathname.startsWith('/demo-pay/')) {
    const id = url.pathname.split('/').pop()
    const order = orders.get(id)
    if (!order) return new Response(null, { status: 404 })
    if (request.method === 'POST' && request.headers.get('Origin') === origin) {
      await db.settle({
        id,
        ref: 'mock-' + id,
        event: 'event-' + id,
        state: 'paid',
        amount: order.amount,
        currency: order.currency
      })
      return Response.redirect(order.back + '#orders', 303)
    }
    return new Response(
      `<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>模拟收银台</title>
      <link rel="stylesheet" href="/maker/style.css"><dialog open><h2>本地模拟收银台</h2>
      <p>一次性购买 ${order.credits} 次 · $${(order.amount / 100).toFixed(2)} USD。不会扣款。</p>
      <form method="post" class="actions"><button class="primary">模拟付款成功</button><a href="${order.back}#cancelled">取消</a></form></dialog></html>`,
      { headers: { 'Content-Type': 'text/html; charset=utf-8' } }
    )
  }
  return asset(url)
}
let origin
const http = createServer(async (req, res) => {
  try {
    if ('http://' + req.headers.host !== origin || !req.url.startsWith('/') || req.url.startsWith('//'))
      throw Error()
    const request = new Request(origin + req.url, {
      method: req.method,
      headers: req.headers,
      ...(req.method === 'POST' ? { body: req, duplex: 'half' } : {})
    })
    const response = await route(request)
    res.writeHead(response.status, Object.fromEntries(response.headers))
    res.end(Buffer.from(await response.arrayBuffer()))
  } catch {
    res.writeHead(404)
    res.end()
  }
})
http.listen(0, '127.0.0.1', () => {
  origin = 'http://127.0.0.1:' + http.address().port
  console.log(origin + '/zh/maker/')
})
for (const signal of ['SIGTERM', 'SIGINT'])
  process.once(signal, async () => {
    http.close()
    await pg.close()
    process.exit()
  })
