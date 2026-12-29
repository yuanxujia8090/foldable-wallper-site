import { requireThat } from './store.mjs'

const noCache = { 'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff' }
const json = (data, status = 200, headers = {}) =>
  Response.json(data, { status, headers: { ...noCache, ...headers } })
const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/
const positive = (n) => Number.isSafeInteger(n) && n > 0 && n <= 100000000
const digest = async (value) => {
  const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value))
  return Array.from(new Uint8Array(bytes), (n) => n.toString(16).padStart(2, '0')).join('')
}

async function bodyOf(request, limit) {
  requireThat(request.headers.get('content-type')?.split(';')[0] === 'application/json', 'json', 415)
  const stream = request.body?.getReader()
  requireThat(stream)
  const decoder = new TextDecoder()
  let raw = '',
    size = 0
  while (true) {
    const { done, value } = await stream.read()
    if (done) return raw + decoder.decode()
    size += value.byteLength
    requireThat(size <= limit, 'large', 413)
    raw += decoder.decode(value, { stream: true })
  }
}

export async function api(request, services, origin) {
  try {
    const url = new URL(request.url),
      path = url.pathname
    const { db, budget, pack, test } = services
    const enabled =
      services.enabled &&
      url.origin === origin &&
      (url.protocol === 'https:' || (test && ['localhost', '127.0.0.1'].includes(url.hostname)))
    const generation = !!(
      enabled &&
      services.imagesOn &&
      [budget.cost, budget.day, budget.month].every(positive) &&
      budget.day >= budget.cost &&
      budget.month >= budget.cost
    )
    const checkout = generation && services.checkoutOn && positive(pack.amount) && positive(pack.credits)
    const info = {
      enabled,
      test,
      demo: !!services.demo,
      generation,
      pack: checkout ? pack : null,
      siteKey: services.siteKey || null
    }
    const cookieName = url.protocol === 'https:' ? '__Host-paper' : 'paper_dev'
    const token = request.headers
      .get('cookie')
      ?.split(/;\s*/)
      .find((c) => c.startsWith(cookieName + '='))
      ?.slice(cookieName.length + 1)
    const cookie = (value) => ({
      'Set-Cookie':
        cookieName +
        '=' +
        value +
        '; Path=/; HttpOnly; SameSite=Lax; Max-Age=' +
        (value ? 604800 : 0) +
        (url.protocol === 'https:' ? '; Secure' : '')
    })
    const key = token && uuid.test(token) ? await digest(token) : null
    if (path === '/api/account' && request.method === 'GET') {
      const user = enabled && key ? await db.session(key) : null
      return json(user ? { ...info, email: user.email, ...(await db.account(user.id)) } : info)
    }
    if (path === '/api/webhook' && request.method === 'POST') {
      // Settlement must remain available when new checkouts or generation are paused.
      requireThat(url.origin === origin, 'origin', 403)
      await services
        .payment()
        .webhook(await bodyOf(request, 512000), request.headers.get('stripe-signature'), db)
      return json({ received: true })
    }
    if (path.startsWith('/api/art/') && request.method === 'GET') {
      const id = path.slice(9)
      const user = enabled && key && (await db.session(key))
      const job = user && uuid.test(id) && (await db.job(user.id, id))
      requireThat(job?.state === 'done' && job.available, 'missing', 404)
      const art = await services.images.get(id)
      requireThat(art, 'missing', 404)
      return new Response(art.body, { headers: { ...noCache, 'Content-Type': art.httpMetadata.contentType } })
    }
    requireThat(request.method === 'POST', 'missing', 404)
    requireThat(url.origin === origin && request.headers.get('Origin') === origin, 'origin', 403)
    if (path === '/api/logout') {
      if (key) await db.logout(key)
      return json({ ok: true }, 200, cookie(''))
    }
    requireThat(enabled, 'paused', 503)
    const raw = await bodyOf(request, 8192)
    let body
    try {
      body = JSON.parse(raw)
    } catch {
      requireThat(false)
    }
    requireThat(body && typeof body === 'object' && !Array.isArray(body))
    const ip = request.headers.get('CF-Connecting-IP') || 'local'
    async function rate(group, value, max) {
      requireThat(await db.allow(await digest(group + ':' + value), max), 'rate', 429)
    }
    if (path === '/api/send' || path === '/api/login') {
      const email = typeof body.email === 'string' ? body.email.trim().toLowerCase() : ''
      requireThat(email.length <= 254 && /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email))
      await rate(path, ip, 20)
      await rate(path, email, path === '/api/send' ? 3 : 8)
      if (path === '/api/send') {
        await services.challenge(body.challenge, ip)
        await services.send(email)
        return json({ ok: true })
      }
      requireThat(typeof body.otp === 'string' && /^\d{6}$/.test(body.otp))
      const user = await services.verify(email, body.otp)
      requireThat(
        user?.id && user.emailVerified === true && user.email.toLowerCase() === email,
        'auth_failed',
        403
      )
      const session = crypto.randomUUID()
      await db.login(user.id, email, await digest(session))
      return json({ ok: true }, 200, cookie(session))
    }
    const user = key && (await db.session(key))
    requireThat(user, 'login', 401)
    const { id, kind, quote, style } = body
    requireThat(typeof id === 'string' && uuid.test(id))
    if (path === '/api/checkout') {
      requireThat(checkout, 'payments_off', 503)
      await rate(path, user.id, 6)
      const order = await db.order(user.id, id, pack, budget)
      const back = origin + (body.zh ? '/zh/maker/' : '/maker/')
      const url = await services.payment().checkout(order, user.email, back)
      return json({ url })
    }
    requireThat(path === '/api/generate', 'missing', 404)
    requireThat(generation, 'paused', 503)
    requireThat(
      body.confirm === true &&
        typeof quote === 'string' &&
        quote.trim() &&
        Array.from(quote).length <= 48 &&
        ['ink', 'paper', 'night'].includes(style) &&
        ['trial', 'paid'].includes(kind)
    )
    await rate(path, user.id, 12)
    await rate(path, ip, 30)
    await services.challenge(body.challenge, ip)
    const job = await db.reserve(user.id, id, kind, style, budget)
    if (job.fresh) {
      try {
        const image = await services.generate(quote, style)
        await services.images.put(id, image.data, { httpMetadata: { contentType: image.type } })
        await db.finish(id, 'done')
        job.state = 'done'
      } catch {
        await db.finish(id, 'held')
        return json({ id, error: 'held' }, 502)
      }
    }
    return json({ id, state: job.state, style: job.style })
  } catch (err) {
    if (err.status && err instanceof Error && err.message === err.code)
      return json({ error: err.code }, err.status)
    return json({ error: 'unavailable' }, 503)
  }
}
