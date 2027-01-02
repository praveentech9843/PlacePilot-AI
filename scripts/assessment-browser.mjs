import assert from 'node:assert/strict'
import { randomBytes, randomUUID } from 'node:crypto'
import { resolve } from 'node:path'
import { chromium } from '../apps/web/node_modules/playwright-core/index.mjs'
import { preview } from '../apps/web/node_modules/vite/dist/node/index.js'

const origin = 'http://127.0.0.1:5175'
const server = await preview({
  root: resolve('apps/web'), configFile: false,
  preview: { host: '127.0.0.1', port: 5175, strictPort: true, proxy: { '/api/v1': 'http://127.0.0.1:8012' } },
})
let browser
const problems = []
try {
  browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage()
  page.setDefaultTimeout(12000)
  const button = name => page.getByRole('button', { name, exact: true })
  const heading = name => page.getByRole('heading', { name, exact: true })
  const saved = () => page.getByText('Saved', { exact: true }).waitFor()
  const email = randomUUID() + '@example.com'
  const password = randomBytes(32).toString('hex')
  page.on('pageerror', error => problems.push(error.message))
  page.on('response', async response => {
    if (response.url().includes('/attempts') && response.ok()) {
      const body = await response.text().catch(() => '')
      if (/correct_option|reference_solution|explanation|expected|option_order|private_answer/.test(body)) problems.push('Private fields')
    }
  })
  async function inspect(name) {
    for (const width of [390, 1440]) {
      await page.setViewportSize({ width, height: 940 })
      await page.evaluate(() => document.fonts.ready)
      const path = '.artifacts/technical-' + name + '-' + width + '.png'
      await page.screenshot({ path, fullPage: true })
      if (!await page.evaluate(() => !!window.axe)) await page.addScriptTag({ path: 'apps/web/node_modules/axe-core/axe.min.js' })
      const issues = await page.evaluate(async () => {
        const violations = (await window.axe.run()).violations.map(v => [v.id, v.nodes.map(n => n.target)])
        if (document.documentElement.scrollWidth > innerWidth) violations.push('overflow')
        return violations
      })
      if (issues.length) problems.push([name, width, issues])
      console.log(name, width, 'issues', JSON.stringify(issues))
    }
  }
  const post = async (path, data, token) => {
    const response = await page.request.fetch(origin + '/api/v1' + path, {
      method: token ? 'PUT' : 'POST', data, headers: { Origin: origin, 'X-CSRF-Token': token ?? '' },
    })
    assert.ok(response.ok(), path + ' ' + response.status())
    return response.json()
  }
  const user = await post('/auth/register', { full_name: 'Test', email, password })
  await post('/profile', { college_name: 'Test', department: 'Test', degree: 'Test', graduation_year: 2026,
    technical_skills: ['Python'] }, user.csrf_token)
  await post('/target', { campaign: 'tcs-india-nqt-2026', version: 1, goal: 'Ninja', skill_focus: 'Python' }, user.csrf_token)
  await page.goto(origin + '/assessment')
  await button('Start assessment').waitFor()
  if (process.argv.includes('--pilot')) {
    await page.getByText('Developer Pilot · Ready').waitFor()
    await page.getByText('124 eligible drafts · 0 missing families').waitFor()
  }
  await inspect('briefing')
  await button('Start assessment').click()
  await heading('Numerical ability').waitFor()
  if (!await page.evaluate(() => !!document.fullscreenElement)) await button('Fullscreen').click()
  await page.evaluate(() => document.exitFullscreen())
  await page.getByText(/You left fullscreen/).waitFor()
  await button('Dismiss').click()
  await page.getByRole('radio').first().check()
  await saved()
  await button('Mark for review').click()
  await saved()
  await button('Next').click()
  await heading('Question 2').waitFor()
  const logout = await page.request.post(origin + '/api/v1/auth/logout', {
    headers: { Origin: origin, 'X-CSRF-Token': user.csrf_token },
  })
  assert.equal(logout.status(), 204)
  await page.reload()
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  assert.ok(await page.evaluate(() => history.state.usr?.returnTo?.startsWith('/assessment/')))
  await button('Sign in').click()
  await page.waitForURL(url => url.pathname !== '/login')
  assert.ok(new URL(page.url()).pathname.startsWith('/assessment/'))
  await heading('Question 2').waitFor()
  await page.reload()
  await heading('Question 2').waitFor()
  await button('Previous').click()
  await heading('Question 1').waitFor()
  assert.ok(await page.getByRole('radio').first().isChecked())
  await button('Marked for review').waitFor()
  await inspect('objective')
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')))
  await page.context().setOffline(true)
  await page.getByText(/Connection lost/).waitFor()
  await button('Clear response').click()
  await page.context().setOffline(false)
  await saved()
  await page.getByRole('radio').last().check()
  await saved()
  const finish = async () => {
    await button('Review section').first().click()
    await button('Complete section').click()
  }
  await finish()
  await heading('Verbal ability').waitFor()
  await heading('Reasoning ability').waitFor()
  await finish()
  await heading('Advanced quantitative & reasoning').waitFor()
  await finish()
  await heading('Advanced coding').waitFor()
  await heading('Constraints').waitFor()
  await heading('Sample output').waitFor()
  const editor = page.getByRole('textbox', { name: 'Python 3 response' })
  await editor.fill('pass')
  await saved()
  await page.reload()
  await editor.getByText('pass').waitFor()
  await inspect('coding')
  await button('Review section').first().click()
  await button('Submit assessment').click()
  await heading('Submission receipt').waitFor()
  await page.getByText(/Grading is pending/).waitFor()
  await heading('Section performance').waitFor({ timeout: 180000 })
  await page.getByText('Skill observations').click()
  await inspect('results')
  await page.getByText('Interview preparation & reflection').click()
  await page.getByLabel('My reflection').fill('Technical verification')
  await button('Save reflection').click()
  await page.getByText('Reflection saved.').waitFor()
  await page.reload()
  await page.getByText('Interview preparation & reflection').click()
  assert.equal(await page.getByLabel('My reflection').inputValue(), 'Technical verification')
  await page.getByRole('link', { name: 'My drive' }).click()
  await page.getByText('View results').click()
  await heading('Section performance').waitFor()
  await page.getByRole('link', { name: 'View diagnosis' }).click()
  await heading('Assessment diagnosis').waitFor()
  await heading('Insufficient evidence').waitFor()
  const finding = page.locator('.finding').first()
  await finding.locator('summary').click()
  await inspect('diagnosis')
  await finding.getByLabel('Feedback type').selectOption('dispute')
  await finding.getByLabel('Describe what happened').fill('Technical verification')
  await finding.getByRole('button', { name: 'Save feedback' }).click()
  await finding.getByText('Dispute recorded.').waitFor()
  await page.reload()
  await page.getByText(/Disputed/).waitFor()
  await page.getByRole('link', { name: 'Open preparation' }).click()
  await heading('Your preparation').waitFor()
  for (const skill of ['Arithmetic', 'State tracking']) {
    await page.getByRole('checkbox', { name: new RegExp(skill) }).check()
  }
  await page.getByLabel('Available minutes').fill('25')
  await inspect('priorities')
  await button('Accept plan').click()
  await heading('Task progress').waitFor()
  const task = skill => page.locator('.study-task').filter({ has: heading(skill) })
  const arithmetic = task('Arithmetic')
  const python = task('State tracking')
  const action = (panel, name) => panel.getByRole('button', { name, exact: true }).click()
  await action(arithmetic, 'Edit task')
  await arithmetic.getByLabel('Study minutes').fill('15')
  await action(arithmetic, 'Save changes')
  await page.getByText(/Plan v2/).waitFor()
  await action(arithmetic, 'Postpone')
  await action(arithmetic, 'Resume task')
  await action(arithmetic, 'Start practice')
  await arithmetic.getByRole('radio').first().check()
  await inspect('practice')
  await action(arithmetic, 'Submit practice')
  await arithmetic.getByText('correct', { exact: true }).waitFor()
  await action(arithmetic, 'Mark complete')
  await page.getByText(/1 completed · 1 pending/).waitFor()
  await action(python, 'Start practice')
  await python.getByRole('textbox', { name: 'Python 3 response' }).fill('pass')
  await inspect('python-practice')
  await action(python, 'Submit practice')
  await python.getByText('wrong answer', { exact: true }).waitFor({ timeout: 90000 })
  await page.reload()
  await page.getByText(/1 correct out of 2 graded exercises/).waitFor()
  await arithmetic.getByText('15 min · completed').waitFor()
  await inspect('preparation')
  await page.getByRole('link', { name: 'Home' }).click()
  await page.getByRole('link', { name: 'My preparation' }).click()
  await page.getByText(/1 completed · 1 pending/).waitFor()
  assert.deepEqual(problems, [])
  console.log('Isolated assessment browser checks passed')
} finally {
  await browser?.close()
  await server.close()
}
