export function requireThat(ok, code = 'invalid', status = 400) {
  if (!ok) throw Object.assign(new Error(code), { code, status })
}

export function store(connect) {
  async function tx(fn) {
    const client = await connect()
    const rows = async (sql, args = []) => (await client.query(sql, args)).rows
    const one = async (...args) => (await rows(...args))[0]
    try {
      await client.query('begin')
      const result = await fn(one, rows)
      await client.query('commit')
      return result
    } catch (err) {
      await client.query('rollback')
      throw err
    } finally {
      await client.release()
    }
  }
  const balance = async (one, user) =>
    (await one('select coalesce(sum(delta),0)::int as n from paper.ledger where owner=$1', [user])).n
  const lock = (one, user) => one('select id from paper.accounts where id=$1 for update', [user])
  const move = (one, user, id, reason, delta) =>
    one('insert into paper.ledger(owner,source,reason,delta) values($1,$2,$3,$4)', [user, id, reason, delta])
  async function checkBudget(one, { cost, day, month }) {
    requireThat(
      [cost, day, month].every((n) => Number.isSafeInteger(n) && n > 0),
      'paused',
      503
    )
    // Serialize only the final site-wide budget check and reservation, never the provider call.
    await one('select pg_advisory_xact_lock(811129)')
    const spent =
      await one(`select coalesce(sum(cost) filter(where created_at>=date_trunc('day',now(),'UTC')),0) as today,
        coalesce(sum(cost),0) as month from paper.jobs where billable and created_at>=date_trunc('month',now(),'UTC')`)
    requireThat(+spent.today + cost <= day && +spent.month + cost <= month, 'budget', 429)
  }
  return {
    login: (user, email, digest) =>
      tx(async (one) => {
        await one('delete from paper.sessions where expires<=now()')
        await one(
          'insert into paper.accounts(id,email) values($1,$2) on conflict(id) do update set email=excluded.email',
          [user, email]
        )
        await one('insert into paper.sessions(owner,digest) values($1,$2)', [user, digest])
      }),
    session: (digest) =>
      tx((one) =>
        one(
          'select id,email from paper.accounts join paper.sessions on owner=id where digest=$1 and expires>now()',
          [digest]
        )
      ),
    logout: (digest) => tx((one) => one('delete from paper.sessions where digest=$1', [digest])),
    allow: (bucket, limit) =>
      tx(async (one) => {
        await one('delete from paper.throttle where expires<=now()')
        const row = await one(
          `insert into paper.throttle values($1,1,now()+interval '10 minutes')
        on conflict(bucket) do update set hits=paper.throttle.hits+1 returning hits`,
          [bucket]
        )
        return row.hits <= limit
      }),
    account: (user) =>
      tx(async (one, rows) => {
        await lock(one, user)
        const jobs = await rows(
          `select id,kind,state,style,created_at,
        (state='done' and created_at>now()-interval '24 hours') as available
        from paper.jobs where owner=$1 order by created_at desc limit 30`,
          [user]
        )
        const claimed = await one(
          "select id from paper.jobs where owner=$1 and kind='trial' and state!='returned'",
          [user]
        )
        const orders = await rows(
          'select id,amount,currency,credits,state,created_at,paid_at,receipt from paper.orders where owner=$1 order by created_at desc limit 30',
          [user]
        )
        const history = await rows(
          'select source,reason,delta,created_at from paper.ledger where owner=$1 order by created_at desc limit 50',
          [user]
        )
        return { balance: await balance(one, user), trial: !claimed, jobs, orders, history }
      }),
    job: (user, id) =>
      tx((one) =>
        one(
          `select id,state,style,created_at>now()-interval '24 hours' as available
      from paper.jobs where owner=$1 and id=$2`,
          [user, id]
        )
      ),
    reserve: (user, id, kind, style, limits) =>
      tx(async (one) => {
        await lock(one, user)
        const old = await one('select id,kind,style,state from paper.jobs where id=$1 and owner=$2', [
          id,
          user
        ])
        if (old) {
          requireThat(old.kind === kind && old.style === style, 'conflict', 409)
          return { ...old, fresh: false }
        }
        if (kind === 'trial') {
          const used = await one(
            "select id from paper.jobs where owner=$1 and kind='trial' and state!='returned'",
            [user]
          )
          requireThat(!used, 'trial_used', 409)
        } else {
          requireThat(kind === 'paid' && (await balance(one, user)) > 0, 'no_credit', 409)
          requireThat(
            !(await one("select id from paper.orders where owner=$1 and state='review'", [user])),
            'review',
            409
          )
        }
        await checkBudget(one, limits)
        await one('insert into paper.jobs(id,owner,kind,style,cost) values($1,$2,$3,$4,$5)', [
          id,
          user,
          kind,
          style,
          limits.cost
        ])
        await move(one, user, id, kind === 'trial' ? 'trial' : 'generation', kind === 'trial' ? 0 : -1)
        return { id, style, kind, fresh: true, state: 'pending' }
      }),
    finish: (id, state, billable = true) =>
      tx(async (one) => {
        requireThat(['done', 'held', 'returned'].includes(state))
        const job = await one('select * from paper.jobs where id=$1 for update', [id])
        requireThat(job, 'missing', 404)
        if (job.state === state) return
        requireThat(['pending', 'held'].includes(job.state), 'conflict', 409)
        await lock(one, job.owner)
        await one('update paper.jobs set state=$2,billable=$3 where id=$1', [
          id,
          state,
          state !== 'returned' || billable
        ])
        if (state === 'returned') {
          const trial = job.kind === 'trial'
          await move(one, job.owner, id, trial ? 'trial_return' : 'return', trial ? 0 : 1)
        }
      }),
    order: (user, id, terms, limits) =>
      tx(async (one) => {
        await checkBudget(one, limits)
        const order = await one(
          `insert into paper.orders(id,owner,amount,currency,credits) values($1,$2,$3,$4,$5)
        on conflict(id) do nothing returning *`,
          [id, user, terms.amount, terms.currency, terms.credits]
        )
        requireThat(order, 'conflict', 409)
        return order
      }),
    settle: ({ id, ref, amount, currency, event, state, receipt = null }) =>
      tx(async (one) => {
        const order = await one('select * from paper.orders where id=$1 for update', [id])
        requireThat(
          order &&
            order.amount === amount &&
            order.currency === currency &&
            (!order.payment_ref || order.payment_ref === ref),
          'payment_mismatch'
        )
        const fresh = await one(
          'insert into paper.events(id,order_id,state) values($1,$2,$3) on conflict do nothing returning id',
          [event, id, state]
        )
        if (!fresh || order.state === 'refunded' || order.state === state) return
        if (state === 'expired' && order.state !== 'created') return
        await lock(one, order.owner)
        if (state === 'paid' && !order.paid_at) await move(one, order.owner, id, 'purchase', order.credits)
        if (state === 'refunded' && order.paid_at) await move(one, order.owner, id, 'refund', -order.credits)
        await one(
          `update paper.orders set state=$2,payment_ref=coalesce($3,payment_ref),receipt=coalesce($4,receipt),
        paid_at=case when $2='paid' then coalesce(paid_at,now()) else paid_at end where id=$1`,
          [id, state, ref, receipt]
        )
      })
  }
}
