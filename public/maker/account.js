const $ = (id) => document.getElementById(id)
const t = (zh, en) => (document.documentElement.lang === 'en' ? en : zh)
const sheet = $('sheet')
const stateNames = {
  created: ['待付款', 'Unpaid'],
  paid: ['已支付', 'Paid'],
  refunded: ['已退款', 'Refunded'],
  expired: ['已关闭', 'Closed'],
  review: ['核对中', 'Under review'],
  pending: ['生成中', 'Pending'],
  done: ['已完成', 'Complete'],
  returned: ['已退回', 'Returned'],
  held: ['待核对', 'On hold'],
  purchase: ['购买次数', 'Credits added'],
  generation: ['生成预留', 'Generation'],
  return: ['退回次数', 'Credit returned'],
  trial: ['免费试用', 'Free trial'],
  trial_return: ['恢复试用', 'Trial returned'],
  refund: ['退款冲销', 'Refund']
}
const styles = {
  ink: ['水墨留白', 'Ink wash'],
  paper: ['青绿纸艺', 'Layered paper'],
  night: ['月夜金线', 'Midnight gold']
}
const errors = {
  auth_failed: ['验证失败，请检查邮箱和验证码。', 'Check your email and code.'],
  challenge: ['请完成人机验证。', 'Complete the verification.'],
  rate: ['请求过于频繁，稍后再试。', 'Too many attempts. Please wait.'],
  budget: ['本站生成预算已达上限，未扣次数。', 'Generation limit reached. No credit used.'],
  trial_used: ['试用已领取，请查看最近作品。', 'Trial already claimed. Check your artwork.'],
  no_credit: ['剩余次数不足。', 'No credits available.'],
  held: ['结果待核对，请查看最近作品，勿重复提交。', 'Outcome pending. Check your artwork before retrying.'],
  login: ['请重新登录。', 'Please sign in again.'],
  popup: ['请允许本页打开收银台窗口。', 'Allow pop-ups to open checkout.'],
  review: ['订单核对中，请联系客服。', 'Order under review. Contact support.'],
  missing: ['图片已不可用，请核对保存期限。', 'Image unavailable. Check its retention period.']
}
const message = (code) =>
  t(
    ...(errors[code] || [
      '服务暂时不可用，请稍后核对记录。',
      'Service unavailable. Check your records later.'
    ])
  )
const amount = (row) =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: row.currency }).format(row.amount / 100)
let user = {},
  screen,
  afterLogin = false,
  busy = false,
  tab = 'jobs',
  widget,
  challengeScript,
  editor
async function api(path, body) {
  const response = await fetch(
    '/api/' + path,
    body
      ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
      : {}
  )
  const data = await response.json()
  if (!response.ok) throw Error(data.error)
  return data
}
function report(error) {
  const msg = message(error.message)
  if (sheet.open) $('sheetError').textContent = msg
  else editor.toast(msg, msg)
}

export function updateActions() {
  $('account').hidden = !user.enabled
  $('account').textContent = user.email ? t('我的账单', 'Account') : t('登录', 'Sign in')
  $('testMode').hidden = !(user.enabled && user.test)
  $('custom').hidden = !user.generation
  $('custom').lastElementChild.textContent =
    busy && screen === 'create'
      ? t('生成中…', 'Creating…')
      : !user.email || user.trial
        ? t('AI 试用 1 张', 'Try AI once')
        : user.balance > 0
          ? t('AI 定制 · ' + user.balance, 'AI · ' + user.balance)
          : t('查看次数', 'My credits')
}
async function refresh() {
  const previous = user.email
  user = await api('account')
  if (previous && previous !== user.email) {
    editor.clear()
    $('records').replaceChildren()
    $('who').textContent = ''
    if (sheet.open && screen !== 'signin') sheet.close()
  }
  updateActions()
}
function removeChallenge() {
  if (widget != null) window.turnstile.remove(widget)
  widget = null
}
async function startChallenge() {
  if (!user.siteKey) return
  if (!challengeScript)
    challengeScript = new Promise((resolve, reject) => {
      const script = document.createElement('script')
      script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'
      script.onload = resolve
      script.onerror = () => reject(Error('challenge'))
      document.head.append(script)
    })
  await challengeScript
  if (sheet.open && screen !== 'billing')
    widget = window.turnstile.render('#challenge', { sitekey: user.siteKey, size: 'flexible' })
}
function open(name, title, button) {
  screen = name
  for (const id of ['signin', 'create', 'billing']) $(id).hidden = id !== name
  $('sheetTitle').textContent = title
  $('submitAction').hidden = !button
  $('submitAction').textContent = button || ''
  $('sheetError').textContent = ''
  removeChallenge()
  if (!sheet.open) sheet.showModal()
  sheet.scrollTop = 0
  if (name !== 'billing') startChallenge().catch(report)
}
function login(next) {
  afterLogin = next
  $('verify').hidden = true
  $('email').readOnly = false
  $('otp').required = false
  $('otp').value = ''
  $('demoNotice').hidden = !user.demo
  open('signin', t('登录 Unfold Paper', 'Sign in'), t('发送验证码', 'Send code'))
  $('email').focus()
}
function create() {
  if (!user.email) return login(true)
  if (!user.generation || (!user.trial && user.balance <= 0)) return billing()
  $('words').textContent = $('quote').value
  $('consent').textContent = user.test
    ? t(
        '测试环境使用已有背景，不外发原句、不实际扣款。',
        'Test mode reuses existing artwork. No quote is sent to Luee or money charged.'
      )
    : t(
        '将原句和风格发送给 Luee 生成 1 张 1536 × 1024 背景。作品可取回 24 小时，换字和下载免费。',
        'Send the quote and style to Luee for one 1536 × 1024 background. Available for 24 hours. Editing and downloads are free.'
      )
  open(
    'create',
    user.trial ? t('试用一次，无需付款', 'One free trial') : t('生成定制背景', 'Custom background'),
    user.trial ? t('免费生成 1 张', 'Generate for free') : t('确认使用 1 次', 'Use 1 credit')
  )
}
function line(title, detail, right) {
  const row = document.createElement('div'),
    copy = document.createElement('div'),
    note = document.createElement('small')
  row.className = 'line record'
  note.textContent = detail
  copy.append(title, note)
  row.append(copy, right)
  $('records').append(row)
}
function records(name) {
  tab = name
  for (const key of ['jobs', 'orders', 'history']) $(key).setAttribute('aria-pressed', String(name === key))
  $('records').replaceChildren()
  const date = (row) =>
    new Date(row.paid_at || row.created_at).toLocaleString(document.documentElement.lang, {
      dateStyle: 'short',
      timeStyle: 'short'
    })
  for (const row of user[name]) {
    if (name === 'orders') {
      const status = document.createElement('span')
      status.textContent = t(...stateNames[row.state])
      if (row.receipt && row.receipt.startsWith('https://pay.stripe.com/')) {
        const link = document.createElement('a')
        link.href = row.receipt
        link.target = '_blank'
        link.rel = 'noreferrer'
        link.textContent = t('收据', 'Receipt')
        status.append(' ', link)
      }
      line(amount(row) + ' · ' + row.credits + t(' 次', ' credits'), date(row) + ' · ' + row.id, status)
    } else if (name === 'history') {
      line(
        t(...stateNames[row.reason]),
        date(row),
        row.delta > 0 ? '+' + row.delta : String(row.delta || '—')
      )
    } else {
      const action = document.createElement('button')
      action.className = 'link'
      action.textContent = row.available
        ? t('使用背景', 'Use art')
        : t(...stateNames[row.state === 'done' ? 'expired' : row.state])
      action.disabled = !row.available
      action.onclick = async () => {
        try {
          await editor.art(row)
          sheet.close()
        } catch {
          report(Error('missing'))
        }
      }
      line(t(...styles[row.style]), date(row), action)
    }
  }
  if (!user[name].length) $('records').textContent = t('暂无记录', 'No records yet')
}
function billing(name = 'jobs') {
  if (!user.email) return login(false)
  open('billing', t('我的账单', 'My account'))
  $('who').textContent = user.email
  $('remaining').textContent = user.trial ? '1' : '0'
  $('balance').textContent = user.balance
  $('buy').hidden = !user.pack
  $('packTerms').textContent = user.test
    ? t('测试环境，没有真实扣款。', 'Test mode. No real charges.')
    : t(
        '一次购买，不自动续费。未使用次数可联系申请退款。',
        'One-time purchase. Contact support about refunds for unused credits.'
      )
  if (user.pack)
    $('buy').textContent =
      t('购买 ' + user.pack.credits + ' 次', 'Buy ' + user.pack.credits + ' credits') +
      ' · ' +
      amount(user.pack) +
      ' USD'
  records(name)
}
function disable(on) {
  busy = on
  for (const key of ['submitAction', 'buy', 'dismiss', 'changeEmail', 'logout']) $(key).disabled = on
  $('email').disabled = on
  $('otp').disabled = on
  $('style').disabled = on
  sheet.setAttribute('aria-busy', String(on))
  updateActions()
}
async function submit() {
  if (busy || (screen === 'signin' && !$('signin').reportValidity())) return
  const challenge = widget != null ? window.turnstile.getResponse(widget) : ''
  const email = $('email').value
  const verifying = !$('verify').hidden
  $('sheetError').textContent = ''
  disable(true)
  try {
    if (screen === 'signin' && !verifying) {
      await api('send', { email, challenge })
      removeChallenge()
      $('email').readOnly = true
      $('verify').hidden = false
      $('otp').required = true
      $('submitAction').textContent = t('验证并登录', 'Verify and sign in')
    } else if (screen === 'signin') {
      await api('login', { email, otp: $('otp').value })
      $('otp').value = ''
      await refresh()
      if (!user.email) throw Error('login')
      if (afterLogin) create()
      else billing()
    } else if (screen === 'create') {
      const kind = user.trial ? 'trial' : 'paid'
      $('submitAction').textContent = t('正在生成，请稍候…', 'Generating…')
      const job = await api('generate', {
        quote: $('words').textContent,
        style: $('style').value,
        id: crypto.randomUUID(),
        kind,
        confirm: true,
        challenge
      })
      await refresh()
      if (job.state !== 'done') throw Error('held')
      await editor.art(job)
      sheet.close()
    }
  } catch (error) {
    if (screen === 'create') {
      try {
        await refresh()
        billing()
      } catch {
        sheet.close()
      }
    }
    if (widget != null) window.turnstile.reset(widget)
    report(error)
  } finally {
    disable(false)
    if (screen === 'signin' && !$('verify').hidden) $('otp').focus()
  }
}

export async function setup(callbacks) {
  editor = callbacks
  $('signin').onsubmit = (e) => {
    e.preventDefault()
    submit()
  }
  $('signin').onkeydown = (e) => {
    if (e.key === 'Enter' && e.target.tagName === 'INPUT') {
      e.preventDefault()
      submit()
    }
  }
  $('submitAction').onclick = submit
  $('dismiss').onclick = () => sheet.close()
  sheet.oncancel = (e) => {
    if (busy) e.preventDefault()
  }
  sheet.onclose = removeChallenge
  $('custom').onclick = () => create()
  $('changeEmail').onclick = () => login(afterLogin)
  $('account').onclick = async () => {
    try {
      await refresh()
      billing()
    } catch (err) {
      report(err)
    }
  }
  for (const key of ['jobs', 'orders', 'history']) $(key).onclick = () => records(key)
  $('logout').onclick = async () => {
    disable(true)
    try {
      await api('logout', {})
      sheet.close()
      $('email').value = ''
      editor.clear()
      $('records').replaceChildren()
      $('who').textContent = ''
      user = {}
      await refresh()
    } catch (err) {
      report(err)
    } finally {
      disable(false)
    }
  }
  $('buy').onclick = async () => {
    if (busy) return
    const target = window.open('about:blank', '_blank')
    if (!target) return report(Error('popup'))
    target.opener = null
    disable(true)
    try {
      const { url } = await api('checkout', {
        id: crypto.randomUUID(),
        zh: document.documentElement.lang !== 'en'
      })
      const pay = new URL(url)
      if (pay.origin !== 'https://checkout.stripe.com' && !(user.demo && pay.origin === location.origin))
        throw Error()
      target.location.replace(pay.href)
      await refresh()
      billing('orders')
    } catch (err) {
      target.close()
      report(err)
    } finally {
      disable(false)
    }
  }
  window.addEventListener('focus', async () => {
    if (!busy && user.email) {
      try {
        await refresh()
        if (user.email && sheet.open && screen === 'billing') billing(tab)
      } catch (err) {
        report(err)
      }
    }
  })
  try {
    await refresh()
    if (user.email && ['#orders', '#cancelled'].includes(location.hash)) billing('orders')
  } catch {
    updateActions()
  }
}
