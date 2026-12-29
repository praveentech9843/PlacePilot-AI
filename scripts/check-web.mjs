import assert from 'node:assert/strict'
import { chromium } from '../apps/web/node_modules/playwright-core/index.mjs'

const expected = process.argv[2] ?? 'ready'
assert.ok(['ready', 'unavailable'].includes(expected))
const browser = await chromium.launch({ channel: 'msedge', headless: true })
try {
  const page = await browser.newPage()
  const api = 'http://127.0.0.1:8000'
  const web = 'http://127.0.0.1:5173'
  const live = await page.request.get(api + '/health/live')
  assert.equal(live.status(), 200)
  assert.deepEqual(await live.json(), { status: 'live' })
  const ready = await page.request.get(api + '/health/ready')
  const code = expected === 'ready' ? 200 : 503
  assert.equal(ready.status(), code)
  console.log('API liveness', live.status(), 'readiness', ready.status())
  for (const width of [1280, 360]) {
    await page.setViewportSize({ width, height: 800 })
    const request = page.waitForResponse(web + '/health/ready')
    await page.goto(web + '/status')
    const response = await request
    assert.equal(response.status(), code)
    const label = 'Service ' + expected
    await page.getByText(label, { exact: true }).waitFor()
    assert.equal(await page.getByRole('heading').innerText(), 'PlacePilot AI')
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    console.log(width, 'px', response.status(), label)
  }
} finally {
  await browser.close()
}
