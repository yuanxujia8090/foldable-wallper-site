// Test the real editor and account API against PostgreSQL, with local provider fixtures.
const { chromium } = require('playwright')
const { spawn } = require('node:child_process')
const { once } = require('node:events')
const assert = require('node:assert/strict')
const fs = require('node:fs')

async function run() {
  const server = spawn(process.execPath, ['scripts/demo.mjs'], { stdio: ['ignore', 'pipe', 'inherit'] })
  let browser
  try {
    const url = (await once(server.stdout, 'data'))[0].toString().trim()
    const origin = new URL(url).origin
    browser = await chromium.launch({ channel: 'chrome' })
    const context = await browser.newContext({ viewport: { width: 1440, height: 960 }, hasTouch: true })
    const page = await context.newPage()
    const issues = []
    let generated = 0
    await context.route('**/*', (r) => {
      const req = r.request()
      if (new URL(req.url()).origin !== origin) {
        issues.push('unexpected external request')
        return r.abort()
      }
      if (req.url().endsWith('/api/generate')) generated++
      else if (req.postData()?.includes('secret')) issues.push('quote disclosed')
      return r.continue()
    })
    page.setDefaultTimeout(5000)
    page.on('pageerror', (e) => issues.push(e.message))
    const click = (id) => page.locator('#' + id).click()
    const show = (id) => page.waitForSelector('#' + id + ':visible')
    const text = (id) => page.textContent('#' + id)
    const check = async (id, value) =>
      page.waitForFunction(([id, value]) => document.getElementById(id).textContent === value, [id, value])
    // A slow alternative must not block the first editable preview.
    const slow = require('../public/maker/catalog.json').items.find((i) => i.id === 'paper-01')
    let pending
    await page.route(origin + slow.preview, (route) => { pending = route }, { times: 1 })
    await page.goto(url, { waitUntil: 'domcontentloaded' })
    await show('moveText')
    assert.ok(pending)
    await page.fill('#quote', '行到水穷处，坐看云起时')
    assert.ok(await page.isEnabled('#save'))
    await page.waitForFunction(() => document.querySelectorAll('#choices button:disabled').length === 1)
    await pending.continue()
    await page.waitForSelector('#choices button:disabled', { state: 'detached' })
    await page.waitForSelector('#choices[aria-busy]', { state: 'detached' })
    const thumbnails = () => page.locator('#choices canvas').evaluateAll(list => list.map(c => c.toDataURL()))
    const before = await thumbnails()
    await page.fill('#quote', '松间明月')
    await page.fill('#quote', '云海')
    await page.waitForSelector('#choices[aria-busy]', { state: 'detached' })
    const after = await thumbnails()
    assert.ok(after.every((src, i) => src !== before[i]))
    await click('reset')
    assert.deepEqual(await thumbnails(), after)
    for (const home of ['/', '/zh/']) {
      await page.goto(origin + home)
      await page.locator('.make').click()
      await show('moveText')
      await show('account')
      assert.equal(await text('account'), home === '/' ? 'Sign in' : '登录')
    }
    await click('example')
    await click('lock')
    const handle = page.locator('#moveText')
    const canvas = page.locator('#preview')
    const image = () => canvas.evaluate((el) => el.toDataURL())
    const initial = await image()
    await handle.press('Shift+ArrowLeft')
    assert.ok((await image()) !== initial)
    await click('resetPosition')
    assert.ok((await image()) === initial)
    const frame = await canvas.boundingBox()
    const box = await handle.boundingBox()
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
    await page.mouse.down()
    await page.mouse.move(frame.x + frame.width / 2, frame.y + frame.height / 2, { steps: 5 })
    assert.ok((await text('moveHint')).includes('折痕'))
    await page.mouse.up()
    const [file] = await Promise.all([page.waitForEvent('download'), click('save')])
    const png = fs.readFileSync(await file.path())
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [2448, 1848])
    await page.fill('#quote', 'secret 云海')
    await click('custom')
    await page.fill('#email', 'demo@example.test')
    await click('submitAction')
    await page.fill('#otp', '111111')
    await click('submitAction')
    await show('sheetError')
    await page.fill('#otp', '123456')
    await click('submitAction')
    await show('create')
    assert.equal(await text('words'), 'secret 云海')
    assert.equal(generated, 0)
    await click('dismiss')
    await click('custom')
    await click('submitAction')
    await show('aiResult')
    assert.equal(generated, 1)
    assert.equal(await page.inputValue('#quote'), 'secret 云海')
    await click('account')
    await show('billing')
    assert.equal(await text('remaining'), '0')
    await click('orders')
    const [checkout] = await Promise.all([context.waitForEvent('page', { timeout: 5000 }), click('buy')])
    checkout.setDefaultTimeout(5000)
    await checkout.getByText('模拟付款成功').click()
    await checkout.waitForURL('**/#orders')
    await checkout.waitForSelector('#billing:visible')
    assert.equal(await checkout.textContent('#balance'), '5')
    assert.ok((await checkout.textContent('#records')).includes('已支付'))
    await checkout.reload()
    await checkout.waitForSelector('#billing:visible')
    assert.equal(await checkout.textContent('#balance'), '5')
    await checkout.close()
    await page.bringToFront()
    await click('dismiss')
    await click('account')
    await check('balance', '5')
    await click('dismiss')
    await click('custom')
    assert.ok((await text('submitAction')).includes('使用 1 次'))
    await click('submitAction')
    await page.waitForSelector('#sheet', { state: 'hidden' })
    await click('account')
    await check('balance', '4')
    await click('history')
    assert.ok((await text('records')).includes('购买次数'))
    await click('jobs')
    await page.locator('#records button').last().click()
    await page.waitForSelector('#sheet', { state: 'hidden' })
    assert.equal(generated, 2)
    await page.setViewportSize({ width: 390, height: 840 })
    await handle.scrollIntoViewIfNeeded()
    const rect = await handle.boundingBox()
    const cdp = await context.newCDPSession(page)
    const x = rect.x + rect.width / 2,
      y = rect.y + rect.height / 2
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] })
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x - 80, y }] })
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
    assert.ok((await handle.boundingBox()).x < rect.x - 65)
    const art = await image()
    const [saved] = await Promise.all([page.waitForEvent('download'), click('save')])
    assert.ok(fs.readFileSync(await saved.path()).equals(Buffer.from(art.split(',')[1], 'base64')))
    for (const lang of ['zh', 'en']) {
      if (lang === 'en') await click('language')
      await click('account')
      await show('billing')
      for (const width of [360, 390, 768, 1024, 1440]) {
        await page.setViewportSize({ width, height: 860 })
        assert.ok(
          await page.evaluate(() =>
            [document.documentElement, document.querySelector('#sheet')].every(
              (el) => el.scrollWidth <= el.clientWidth + 1
            )
          ),
          lang + width
        )
      }
      await click('dismiss')
    }
    await click('account')
    await click('logout')
    await check('account', 'Sign in')
    assert.ok(await page.isHidden('#aiResult'))
    assert.ok(
      await page.evaluate(
        () => !location.href.includes('secret') && !localStorage.length && !sessionStorage.length
      )
    )
    assert.equal(generated, 2)
    assert.deepEqual(issues, [])
    console.log(
      'PASS gallery → drag → sign-in → trial → checkout → credits → private image → logout (simulated providers)'
    )
  } finally {
    if (browser) await browser.close()
    server.kill()
  }
}
run().catch((err) => {
  console.error(err)
  process.exitCode = 1
})
