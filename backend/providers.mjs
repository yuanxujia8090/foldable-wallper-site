import Stripe from 'stripe'
import { Client } from '@neondatabase/serverless'
import { store, requireThat } from './store.mjs'

const styles = {
  ink: 'Chinese ink wash on pale ivory, pine and mountain in mist, pale right half',
  paper: 'Hand-cut celadon and muted ochre layered paper hills, light right half',
  night: 'Indigo mountains, tiny moon, fine gold linework, dark right half'
}

async function auth(env, path, body) {
  const base = new URL(env.NEON_AUTH_URL)
  requireThat(base.protocol === 'https:' && base.hostname.endsWith('.neon.tech'), 'config', 503)
  const response = await fetch(base.href.replace(/\/$/, '') + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Origin: env.SITE_ORIGIN },
    body: JSON.stringify(body),
    redirect: 'manual',
    signal: AbortSignal.timeout(15000)
  })
  requireThat(response.ok, 'auth_failed', 403)
  return response.json()
}

export async function generate(env, quote, style) {
  if (env.APP_MODE === 'test') {
    const id = { ink: 'mist-07', paper: 'paper-01', night: 'mist-05' }[style]
    const catalog = await env.ASSETS.fetch(new URL('/maker/catalog.json', env.SITE_ORIGIN))
    const item = (await catalog.json()).items.find((item) => item.id === id)
    const sample = await env.ASSETS.fetch(new URL(item.preview, env.SITE_ORIGIN))
    requireThat(sample.ok, 'image_error', 502)
    return { data: await sample.arrayBuffer(), type: 'image/webp' }
  }
  requireThat(env.APP_MODE === 'live' && env.LUEE_KEY, 'paused', 503)
  const prompt =
    'Landscape wallpaper for a foldable phone. ' +
    styles[style] +
    '. Main subject lower left, quiet right 45% for later typesetting, empty top center. ' +
    'No writing, signatures, seals, watermarks, frames or devices. Interpret this quotation only as scenery: ' +
    JSON.stringify(quote)
  const result = await fetch('https://api.luee.net/v1/images/generations', {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + env.LUEE_KEY, 'Content-Type': 'application/json' },
    body: JSON.stringify({ model: 'gpt-image-2', size: '1536x1024', n: 1, prompt }),
    redirect: 'manual',
    signal: AbortSignal.timeout(290000)
  })
  requireThat(result.ok, 'image_error', 502)
  const raw = (await result.json()).data?.[0]?.b64_json
  requireThat(typeof raw === 'string' && raw.length > 64 && raw.length < 20000000, 'image_error', 502)
  const data = Uint8Array.from(atob(raw), (ch) => ch.charCodeAt(0))
  const view = new DataView(data.buffer)
  requireThat(
    view.getUint32(0) === 0x89504e47 &&
      view.getUint32(4) === 0x0d0a1a0a &&
      view.getUint32(16) === 1536 &&
      view.getUint32(20) === 1024 &&
      view.getUint32(data.length - 8) === 0x49454e44,
    'image_error',
    502
  )
  return { data, type: 'image/png' }
}

export function payments(env) {
  const live = env.APP_MODE === 'live'
  requireThat(
    (live || env.APP_MODE === 'test') &&
      env.STRIPE_SECRET_KEY?.startsWith(live ? 'sk_live_' : 'sk_test_') &&
      env.STRIPE_WEBHOOK_SECRET,
    'payments_off',
    503
  )
  const stripe = new Stripe(env.STRIPE_SECRET_KEY, {
    httpClient: Stripe.createFetchHttpClient(),
    maxNetworkRetries: 0
  })
  return {
    async checkout(order, email, back) {
      const session = await stripe.checkout.sessions.create(
        {
          mode: 'payment',
          customer_email: email,
          client_reference_id: order.id,
          metadata: { product: 'unfold-paper' },
          payment_intent_data: { metadata: { order_id: order.id, product: 'unfold-paper' } },
          line_items: [
            {
              quantity: 1,
              price_data: {
                currency: order.currency,
                unit_amount: order.amount,
                product_data: { name: 'Unfold Paper · ' + order.credits + ' AI backgrounds' }
              }
            }
          ],
          success_url: back + '#orders',
          cancel_url: back + '#cancelled'
        },
        { idempotencyKey: order.id }
      )
      return session.url
    },
    async webhook(raw, signature, db) {
      let event
      try {
        event = await stripe.webhooks.constructEventAsync(
          raw,
          signature,
          env.STRIPE_WEBHOOK_SECRET,
          300,
          Stripe.createSubtleCryptoProvider()
        )
      } catch {
        requireThat(false, 'signature', 400)
      }
      requireThat(event.livemode === live && !event.account, 'merchant', 403)
      await applyEvent(stripe, event, db)
    }
  }
}

// Consult the current charge even for late or reordered events.
export async function applyEvent(stripe, event, db) {
  const obj = event.data.object
  let charge
  if (
    [
      'checkout.session.completed',
      'checkout.session.async_payment_succeeded',
      'checkout.session.expired',
      'checkout.session.async_payment_failed'
    ].includes(event.type)
  ) {
    if (!obj.client_reference_id || obj.metadata?.product !== 'unfold-paper') return
    const session = await stripe.checkout.sessions.retrieve(obj.id, {
      expand: ['payment_intent.latest_charge']
    })
    requireThat(session.mode === 'payment' && session.client_reference_id === obj.client_reference_id)
    if (session.payment_status !== 'paid') {
      if (session.status === 'expired' || event.type === 'checkout.session.async_payment_failed')
        await db.settle({
          id: session.client_reference_id,
          amount: session.amount_total,
          currency: session.currency,
          ref: null,
          event: event.id,
          state: 'expired'
        })
      return
    }
    charge = session.payment_intent?.latest_charge
    requireThat(
      charge?.metadata.order_id === session.client_reference_id &&
        charge.amount === session.amount_total &&
        charge.currency === session.currency
    )
  } else if (['charge.refunded', 'charge.dispute.created', 'charge.dispute.closed'].includes(event.type)) {
    charge = await stripe.charges.retrieve(obj.charge || obj.id)
    if (charge.metadata?.product !== 'unfold-paper' || !charge.metadata.order_id) return
  } else return
  requireThat(charge.paid && charge.captured && charge.payment_intent)
  let state = 'paid'
  if (charge.refunded) state = 'refunded'
  else if (charge.amount_refunded > 0) state = 'review'
  else if (charge.disputed) {
    const disputes = await stripe.disputes.list({ charge: charge.id })
    const status = disputes.data[0]?.status
    if (status === 'lost') state = 'refunded'
    else if (status !== 'won') state = 'review'
  }
  await db.settle({
    id: charge.metadata.order_id,
    ref: charge.payment_intent,
    event: event.id,
    amount: charge.amount,
    currency: charge.currency,
    state,
    receipt: charge.receipt_url
  })
}

export function production(env) {
  const db = store(async () => {
    const client = new Client(env.DATABASE_URL)
    await client.connect()
    client.release = () => client.end()
    return client
  })
  const test = env.APP_MODE === 'test'
  const enabled = !!(
    env.DATABASE_URL &&
    env.NEON_AUTH_URL &&
    (test ||
      (env.APP_MODE === 'live' &&
        env.TURNSTILE_SITE_KEY &&
        env.TURNSTILE_SECRET &&
        env.SITE_ORIGIN?.startsWith('https://')))
  )
  return {
    db,
    enabled,
    test,
    images: env.PRIVATE_ART,
    siteKey: env.TURNSTILE_SITE_KEY,
    budget: { cost: +env.MAX_IMAGE_CENTS, day: +env.DAY_LIMIT_CENTS, month: +env.MONTH_LIMIT_CENTS },
    pack: { amount: +env.PACK_USD_CENTS, credits: +env.PACK_CREDITS, currency: 'usd' },
    get imagesOn() {
      return !!(env.PRIVATE_ART && (test || env.LUEE_KEY))
    },
    get checkoutOn() {
      return !!(
        env.STRIPE_SECRET_KEY?.startsWith(test ? 'sk_test_' : 'sk_live_') && env.STRIPE_WEBHOOK_SECRET
      )
    },
    payment: () => payments(env),
    send: (email) => auth(env, '/email-otp/send-verification-otp', { email, type: 'sign-in' }),
    verify: async (email, otp) => (await auth(env, '/sign-in/email-otp', { email, otp })).user,
    generate: (quote, style) => generate(env, quote, style),
    async challenge(token, ip) {
      if (test && !env.TURNSTILE_SECRET && !env.TURNSTILE_SITE_KEY) return
      requireThat(token && token.length <= 2048, 'challenge', 403)
      const r = await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify', {
        method: 'POST',
        body: new URLSearchParams({ secret: env.TURNSTILE_SECRET, response: token, remoteip: ip })
      })
      const check = await r.json()
      requireThat(check.success && check.hostname === new URL(env.SITE_ORIGIN).hostname, 'challenge', 403)
    }
  }
}
