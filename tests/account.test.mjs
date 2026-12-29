import test, { before, after } from 'node:test'
import assert from 'node:assert/strict'
import { localDB } from '../scripts/local-db.mjs'
import { store } from '../backend/store.mjs'

let pg, db
before(async () => {
  pg = await localDB()
  db = store(pg.connect)
  for (const id of ['alice', 'bob', 'third']) await db.login(id, id + '@example.test', crypto.randomUUID())
})
after(async () => pg?.close())
const budget = { cost: 10, day: 100, month: 200 }
const trial = (user, id = crypto.randomUUID(), limits = budget) =>
  db.reserve(user, id, 'trial', 'ink', limits)

test('one trial across concurrent requests, pending blocks retries, confirmed failure releases', async () => {
  const claims = await Promise.allSettled([trial('alice'), trial('alice')])
  const [ok] = claims.filter((v) => v.status === 'fulfilled')
  assert.equal(claims.filter((v) => v.status === 'rejected' && v.reason.code === 'trial_used').length, 1)
  const job = ok.value
  assert.equal((await trial('alice', job.id)).fresh, false)
  await db.finish(job.id, 'held')
  await assert.rejects(trial('alice'), { code: 'trial_used' })
  assert.equal(await db.job('bob', job.id), undefined)
  await db.finish(job.id, 'returned', false)
  assert.equal((await db.account('alice')).trial, true)
  await db.finish((await trial('alice')).id, 'done')
  await assert.rejects(trial('bob', undefined, { ...budget, day: 10 }), { code: 'budget' })
  await assert.rejects(trial('bob', undefined, { ...budget, month: 10 }), { code: 'budget' })
  await assert.rejects(
    db.order(
      'bob',
      crypto.randomUUID(),
      { amount: 299, currency: 'usd', credits: 5 },
      { ...budget, day: 10 }
    ),
    { code: 'budget' }
  )
  assert.equal((await db.account('bob')).trial, true)
})

test('one credit grant per verified order, final credit races, failed jobs returned once, refund reversed once', async () => {
  const id = crypto.randomUUID()
  const terms = { credits: 1, currency: 'usd', amount: 199 }
  await db.order('bob', id, terms, budget)
  const payment = { id, ref: 'pi_1', amount: 199, currency: 'usd', event: 'evt_1', state: 'paid' }
  await assert.rejects(db.settle({ ...payment, amount: 1 }), { code: 'payment_mismatch' })
  await Promise.all([db.settle(payment), db.settle({ ...payment, event: 'evt_2' })])
  assert.equal((await db.account('bob')).balance, 1)
  assert.deepEqual((await db.account('third')).orders, [])
  const attempts = await Promise.allSettled(
    [0, 1].map(() => db.reserve('bob', crypto.randomUUID(), 'paid', 'ink', budget))
  )
  assert.equal(attempts.filter((v) => v.reason?.code === 'no_credit').length, 1)
  const job = attempts.find((v) => v.value).value
  await db.finish(job.id, 'returned', true)
  await db.finish(job.id, 'returned', true)
  assert.equal((await db.account('bob')).balance, 1)
  await db.settle({ ...payment, event: 'evt_3', state: 'refunded' })
  await db.settle({ ...payment, event: 'evt_4' })
  assert.equal((await db.account('bob')).balance, 0)
  assert.equal((await db.account('bob')).orders[0].state, 'refunded')
})

import { api } from '../backend/api.mjs'
import { payments, applyEvent, production } from '../backend/providers.mjs'
import Stripe from 'stripe'
import { onRequest as route } from '../functions/api/[[path]].js'
import { onRequest as withProviders } from '../backend/pages/_middleware.js'

test('Pages without npm serves the editor, and configured accounts require the full build', async () => {
  const origin = 'https://example.test'
  const context = { request: new Request(origin + '/api/account'), env: {}, data: {} }
  const preview = await (await route(context)).json()
  assert.equal(preview.enabled, false)
  assert.equal(preview.generation, false)
  assert.equal(preview.pack, null)
  context.env = { APP_MODE: 'test', SITE_ORIGIN: origin, DATABASE_URL: 'mock', NEON_AUTH_URL: 'mock' }
  assert.equal((await route(context)).status, 503)
  const full = await withProviders({ ...context, next: () => route(context) })
  assert.equal((await full.json()).enabled, true)
})

test('session, CSRF, ownership, explicit consent, stale login and private retries', async () => {
  const origin = 'https://example.test'
  const services = {
    db,
    enabled: true,
    test: true,
    imagesOn: true,
    budget,
    checkoutOn: false,
    challenge: async () => {},
    send: async () => {},
    verify: async (email) => ({ id: email, email, emailVerified: true }),
    images: new Map(),
    generate: async () => ({ data: 'picture', type: 'image/png' })
  }
  let calls = 0
  const data = new Map()
  services.images = {
    put: (id, body, meta) => {
      calls++
      data.set(id, { body, ...meta })
    },
    get: (id) => data.get(id)
  }
  let cookie = ''
  function call(path, body, from = origin, svc = services) {
    const req = new Request(origin + '/api/' + path, {
      method: body ? 'POST' : 'GET',
      headers: { cookie, Origin: from, 'Content-Type': 'application/json' },
      body: body ? JSON.stringify(body) : undefined
    })
    return api(req, svc, origin)
  }
  assert.equal((await (await call('account', null, origin, production({}))).json()).enabled, false)
  const body = { id: crypto.randomUUID(), kind: 'trial', style: 'ink', quote: '一', confirm: true }
  assert.equal((await call('generate', body)).status, 401)
  const email = 'studio@example.test'
  assert.equal((await call('send', { email }, 'https://wrong.test')).status, 403)
  const login = await call('login', { email, otp: '123456' })
  assert.match(login.headers.get('set-cookie'), /HttpOnly; SameSite=Lax;.*Secure/)
  cookie = login.headers.get('set-cookie').split(';')[0]
  assert.equal((await call('generate', { ...body, confirm: false })).status, 400)
  assert.equal((await call('generate', body)).status, 200)
  assert.equal((await call('generate', body)).status, 200)
  assert.equal(calls, 1)
  const art = await call('art/' + body.id)
  assert.equal(await art.text(), 'picture')
  assert.match(art.headers.get('cache-control'), /no-store/)
  const account = await (await call('account')).json()
  assert.equal(account.trial, false)
  assert.equal(JSON.stringify(account).includes('一'), false)
  await call('logout', {})
  assert.equal((await call('art/' + body.id)).status, 404)
  const other = await call('login', { email: 'other@example.test', otp: '123456' })
  cookie = other.headers.get('set-cookie').split(';')[0]
  assert.equal((await call('art/' + body.id)).status, 404)
  services.generate = async () => {
    throw Error('hidden')
  }
  const held = await call('generate', { ...body, id: crypto.randomUUID() })
  assert.equal(held.status, 502)
  assert.equal((await held.json()).error, 'held')
  assert.equal((await call('generate', { ...body, id: crypto.randomUUID() })).status, 409)
})

test('Stripe verifies signatures, ignores unpaid redirects, checks retrieved session and charge', async () => {
  const secret = 'test-only-signing-fixture'
  const app = payments({
    APP_MODE: 'test',
    STRIPE_SECRET_KEY: 'sk_test_fixture',
    STRIPE_WEBHOOK_SECRET: secret
  })
  await assert.rejects(app.webhook('{}', 'wrong', db), { code: 'signature' })
  const payload = JSON.stringify({ livemode: false, type: 'ignored', data: { object: {} } })
  const fixture = new Stripe('sk_test_fixture')
  const header = fixture.webhooks.generateTestHeaderString({ payload, secret })
  await app.webhook(payload, header, db)
  const id = crypto.randomUUID()
  await db.order('third', id, { amount: 299, currency: 'usd', credits: 5 }, budget)
  const session = {
    mode: 'payment',
    client_reference_id: id,
    payment_status: 'unpaid',
    currency: 'usd',
    amount_total: 299
  }
  const stripe = { checkout: { sessions: { retrieve: async () => session } } }
  const event = {
    type: 'checkout.session.completed',
    data: { object: { id: 'cs_1', client_reference_id: id, metadata: { product: 'unfold-paper' } } },
    id: 'evt_checkout'
  }
  await applyEvent(stripe, event, db)
  assert.equal((await db.account('third')).balance, 0)
  session.payment_status = 'paid'
  session.payment_intent = {
    latest_charge: {
      metadata: { order_id: id },
      currency: 'usd',
      amount: 299,
      payment_intent: 'pi_2',
      paid: true,
      captured: true
    }
  }
  await applyEvent(stripe, event, db)
  assert.equal((await db.account('third')).balance, 5)
})

test('budget is shared even when two different accounts claim at once', async () => {
  const pool = await localDB()
  try {
    const site = store(pool.connect)
    const users = ['one', 'two']
    for (const id of users) await site.login(id, id + '@example.test', crypto.randomUUID())
    const attempts = await Promise.allSettled(
      users.map((id) => site.reserve(id, crypto.randomUUID(), 'trial', 'ink', { cost: 5, day: 5, month: 10 }))
    )
    assert.equal(attempts.filter((v) => v.status === 'fulfilled').length, 1)
    assert.equal(attempts.filter((v) => v.reason?.code === 'budget').length, 1)
    const client = await pool.connect()
    try {
      const { readFileSync } = await import('node:fs')
      const [summary] = await client.query(readFileSync('backend/report.sql', 'utf8'))
      assert.equal(+summary.rows[0].reserved_usd_cents, 5)
    } finally {
      client.release()
    }
  } finally {
    await pool.close()
  }
})

test('refund before a delayed paid event cannot grant credits', async () => {
  const id = crypto.randomUUID()
  await db.order('alice', id, { amount: 299, currency: 'usd', credits: 5 }, budget)
  const frame = { id, ref: 'pi_delayed', amount: 299, currency: 'usd' }
  await db.settle({ ...frame, event: 'earlier', state: 'refunded' })
  await db.settle({ ...frame, event: 'later', state: 'paid' })
  assert.equal((await db.account('alice')).balance, 0)
})

test('rate limit, misconfiguration and handler failure do not grant free generations', async () => {
  assert.equal(await db.allow('test-counter', 1), true)
  assert.equal(await db.allow('test-counter', 1), false)
  assert.throws(
    () =>
      payments({
        APP_MODE: 'test',
        STRIPE_SECRET_KEY: 'sk_live_fixture',
        STRIPE_WEBHOOK_SECRET: 'example'
      }),
    { code: 'payments_off' }
  )
  const disabled = production({ APP_MODE: 'live', DATABASE_URL: 'fake', NEON_AUTH_URL: 'fake' })
  assert.equal(disabled.enabled, false)
  await assert.rejects(trial('third', undefined, { ...budget, cost: 0 }), { code: 'paused' })
  assert.equal((await db.account('third')).trial, true)
})

test('partial refund puts spending on hold, full refund reverses the pack once', async () => {
  await db.login('buyer', 'buyer@example.test', crypto.randomUUID())
  const order = await db.order(
    'buyer',
    crypto.randomUUID(),
    { amount: 299, currency: 'usd', credits: 5 },
    budget
  )
  await db.settle({
    id: order.id,
    event: 'evt_sale',
    state: 'paid',
    amount: 299,
    currency: 'usd',
    ref: 'pi_sale'
  })
  const charge = {
    id: 'ch_1',
    metadata: { order_id: order.id, product: 'unfold-paper' },
    payment_intent: 'pi_sale',
    amount: 299,
    amount_refunded: 100,
    currency: 'usd',
    paid: true,
    captured: true
  }
  const stripe = { charges: { retrieve: async () => charge } }
  const event = { id: 'partial', type: 'charge.refunded', data: { object: charge } }
  await applyEvent(stripe, event, db)
  await assert.rejects(db.reserve('buyer', crypto.randomUUID(), 'paid', 'ink', budget), { code: 'review' })
  charge.refunded = true
  await applyEvent(stripe, { ...event, id: 'full' }, db)
  await applyEvent(stripe, { ...event, id: 'repeat' }, db)
  assert.equal((await db.account('buyer')).balance, 0)
})
