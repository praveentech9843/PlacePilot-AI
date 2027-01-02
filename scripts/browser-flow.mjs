import assert from 'node:assert/strict'
import { randomBytes } from 'node:crypto'
import { resolve } from 'node:path'
import { chromium } from '../apps/web/node_modules/playwright-core/index.mjs'
import { preview } from '../apps/web/node_modules/vite/dist/node/index.js'

const email = process.env.PLACEPILOT_BROWSER_EMAIL
assert.match(email ?? '', /^browser-[a-f0-9]{32}@example\.com$/)
const password = randomBytes(30).toString('hex')
const origin = 'http://127.0.0.1:5175'
const server = await preview({
  root: resolve('apps/web'), configFile: false,
  preview: {
    host: '127.0.0.1', port: 5175, strictPort: true,
    proxy: { '/api/v1': 'http://127.0.0.1:8012', '/health': 'http://127.0.0.1:8012' },
  },
})
const failures = []
let browser
try {
  browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1487, height: 1058 } })
  page.setDefaultTimeout(8000)
  page.on('pageerror', err => failures.push(err.message))
  page.on('response', r => {
    if (r.status() >= 400 && !r.url().includes('/api/v1/')) failures.push(r.url())
  })
  const writes = []
  page.on('request', req => {
    if (req.method() === 'PUT' || req.url().endsWith('/auth/logout')) {
      writes.push(Boolean(req.headers()['x-csrf-token']))
    }
  })

  async function inspect(view, name, snapshot = false) {
    await view.evaluate(() => document.fonts.ready)
    if (snapshot) await view.screenshot({ path: '.artifacts/' + name + '.png', fullPage: true })
    const overflow = await view.evaluate(() => document.documentElement.scrollWidth - innerWidth)
    if (overflow > 0) failures.push(name + ' overflows by ' + overflow)
    if (!(await view.evaluate(() => Boolean(window.axe)))) {
      await view.addScriptTag({ path: 'apps/web/node_modules/axe-core/axe.min.js' })
    }
    const problems = await view.evaluate(async () => {
      const result = await window.axe.run()
      return result.violations.map(v => [v.id, v.nodes.map(n => n.target)])
    })
    if (problems.length) failures.push([name, problems])
    console.log(name, 'overflow', overflow, 'axe violations', problems.length)
  }

  const button = (name, view = page) => view.getByRole('button', { name, exact: true })
  const link = (name, view = page) => view.getByRole('link', { name, exact: true })
  const fill = (name, value) => page.getByLabel(name, { exact: true }).fill(value)
  const signIn = async value => {
    await fill('Email address', email)
    await fill('Password', value)
    await button('Sign in').click()
  }
  await page.goto(origin + '/dashboard')
  await page.waitForURL(origin + '/login')
  await inspect(page, 'login', true)
  await link('Create an account').click()
  await inspect(page, 'registration')
  await fill('Full name', 'Student')
  await fill('Email address', email)
  await fill('Password', password)
  await button('Create account').click()
  await page.waitForURL(origin + '/onboarding')
  await page.goto(origin + '/dashboard')
  await page.waitForURL(origin + '/onboarding')
  await inspect(page, 'onboarding')
  assert.equal(await page.evaluate(async () => (await fetch('/api/v1/auth/logout', {
    method: 'POST',
  })).status), 403)
  await fill('College name', 'Integration test')
  await fill('Degree', 'Test degree')
  await fill('Graduation year', '2026')
  await fill('Department or branch', 'Test branch')
  await page.locator('#skills').fill('SQL, sql')
  await button('Add').click()
  await page.getByRole('alert').waitFor()
  await page.locator('#skills').fill('SQL, Python')
  await button('Continue to dashboard').click()
  await page.waitForURL(origin + '/dashboard')
  await page.reload()
  await page.getByText('Welcome, Student').waitFor()
  await page.locator('.greeting').getByText(/Class of 2026/).waitFor()
  await link('Ninja').waitFor()
  await inspect(page, 'desktop', true)
  for (const width of [1280, 1151, 1024, 851, 768, 641, 390, 320]) {
    await page.setViewportSize({ width, height: 850 })
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
    assert.ok(overflow <= 0, 'Dashboard overflow at ' + width)
    if (width === 768) await inspect(page, 'tablet', true)
  }
  await page.setViewportSize({ width: 1487, height: 1058 })
  await link('Mentor').click()
  await page.getByRole('heading', { name: 'Your personal mentor' }).waitFor()
  await page.getByText('Complete a drive to get personalized guidance.', { exact: false }).waitFor()
  await link('Home').click()
  await link('Progress').click()
  assert.ok(await page.evaluate(() => Boolean(document.querySelector(':target'))))
  await button('How drives work').click()
  await inspect(page, 'guide')
  await page.keyboard.press('Escape')
  await link('Ninja').click()
  await page.getByRole('radio', { name: 'Ninja' }).waitFor()
  assert.equal(await page.locator('input[value=Ninja]').isChecked(), true)
  await inspect(page, 'drive', true)
  await page.getByText('0 drafted · 0 reviewed · 0 published').waitFor()
  await page.getByText('PlacePilot practice plan · 62 questions per form').click()
  await page.getByText('Two comparable forms need 124 more eligible families.').waitFor()
  assert.equal(await page.locator('.inventory .timing').count(), 5)
  assert.equal(await page.getByRole('button', { name: 'Start assessment' }).count(), 0)
  await inspect(page, 'inventory', true)
  assert.equal(await page.getByText('Tata Consultancy Services · Official campaign').getAttribute('href'),
    'https://www.tcs.com/careers/india/tcs-all-india-nqt-hiring')
  await page.getByLabel('Skill focus (optional)').selectOption('Python')
  await button('Confirm target').click()
  await page.waitForURL(origin + '/dashboard')
  await page.reload()
  await page.getByText('Your target · Ninja').waitFor()
  await link('View drive pattern').click()
  await page.getByRole('radio', { name: /Ninja/ }).waitFor()
  await link('Home', page.getByRole('navigation')).click()
  await link('My drive').click()
  await button('Start assessment').waitFor()
  assert.ok(await button('Start assessment').isDisabled())
  await inspect(page, 'blocked-briefing', true)
  await link('Company drives').click()
  await page.getByText('Report a source issue').click()
  await page.getByLabel('What needs review?').fill('Integration test')
  await button('Submit private report').click()
  await page.getByText('Report status · open').waitFor()
  await page.getByRole('radio', { name: 'Digital' }).check()
  await button('Confirm target').click()
  await page.getByText('Your target · Digital').waitFor()
  await inspect(page, 'saved', true)
  await link('Profile').click()
  await inspect(page, 'profile')
  await button('Remove SQL').click()
  await fill('Department or branch', 'Updated branch')
  await button('Save changes').click()
  await page.waitForURL(origin + '/dashboard')
  await page.goto(origin + '/profile')
  assert.equal(await page.getByLabel('Department or branch').inputValue(), 'Updated branch')
  await button('Remove Python').waitFor()
  assert.equal(await button('Remove SQL').count(), 0)
  await link('Sign out').click()
  await inspect(page, 'logout')
  await button('Sign out').click()
  await page.waitForURL(origin + '/login')
  await page.goto(origin + '/profile')
  await page.waitForURL(origin + '/login')
  await signIn(password + 'x')
  await page.getByRole('alert').waitFor()
  await signIn(password)
  await page.waitForURL(origin + '/dashboard')
  const cookies = await page.context().cookies()
  assert.ok(cookies.some(c => c.httpOnly && c.sameSite === 'Strict'))
  assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length), 0)
  assert.deepEqual(writes, [false, true, true, true, true, true])

  const phone = await browser.newPage({
    viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true,
  })
  await phone.goto(origin + '/login')
  await phone.getByLabel('Email address').waitFor()
  await inspect(phone, 'mobile-login', true)
  await phone.getByLabel('Email address').fill(email)
  await phone.locator('#password').fill(password)
  await button('Sign in', phone).tap()
  await phone.waitForURL(origin + '/dashboard')
  await phone.getByText('Your target · Digital').waitFor()
  await inspect(phone, 'mobile', true)
  await link('Prime', phone).tap()
  await phone.getByRole('radio', { name: 'Prime' }).waitFor()
  await inspect(phone, 'mobile-drive', true)
  await phone.getByText('0 drafted · 0 reviewed · 0 published').waitFor()
  await button('Confirm target', phone).tap()
  await phone.getByText('Your target · Prime').waitFor()
  await button('Open navigation', phone).tap()
  await inspect(phone, 'drawer')
  await link('Progress', phone).tap()
  await phone.waitForURL(origin + '/dashboard#progress')
  await button('Open navigation', phone).tap()
  await link('Profile', phone).tap()
  await phone.waitForURL(origin + '/profile')
  await inspect(phone, 'mobile-profile')
  await phone.context().clearCookies()
  await button('Save changes', phone).tap()
  await phone.getByText('Your session expired. Please sign in again.').waitFor()
  assert.deepEqual(failures, [])
  console.log('Isolated Edge journey passed')
} finally {
  await browser?.close()
  await server.close()
}
