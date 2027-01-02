// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { App } from './App'
import { accounts, catalogue } from './api'

const request = vi.fn()
function failure(status: number, code: string) {
  return Response.json({ code, message: '', request_id: crypto.randomUUID() }, { status })
}

function open(path: string) {
  render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>)
}

beforeEach(() => {
  request.mockReset()
  vi.stubGlobal('scrollTo', vi.fn())
  vi.stubGlobal('fetch', request)
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it.each(['/dashboard', '/profile', '/onboarding', '/logout', '/assessment', '/assessment/abc', '/assessment/abc/diagnosis', '/preparation', '/preparation/abc'])('guards %s before showing private content', async path => {
  request.mockResolvedValueOnce(failure(401, 'unauthorized'))
  open(path)
  expect(screen.getByRole('status').textContent).toContain('Restoring')
  await screen.findByRole('button', { name: 'Sign in' })
  expect(request).toHaveBeenCalledWith('/api/v1/auth/me', expect.objectContaining({
    credentials: 'same-origin', cache: 'no-store',
  }))
  expect(request).toHaveBeenCalledTimes(1)
})

it('retries a failed session lookup without revealing protected data', async () => {
  request.mockRejectedValueOnce(new TypeError()).mockResolvedValueOnce(failure(401, 'unauthorized'))
  open('/dashboard')
  fireEvent.click(await screen.findByText('Try again'))
  await screen.findByText('Welcome back')
  expect(request).toHaveBeenCalledTimes(2)
})

it('validates the minimum registration password length and toggles visibility', async () => {
  request.mockResolvedValueOnce(failure(401, 'unauthorized'))
  open('/register')
  const password = await screen.findByLabelText('Password') as HTMLInputElement
  expect(password.minLength).toBe(12)
  expect(password.type).toBe('password')
  fireEvent.click(screen.getByLabelText('Show password'))
  expect(password.type).toBe('text')
  expect(request).toHaveBeenCalledTimes(1)
})

it('distinguishes a missing profile from an unavailable service', async () => {
  request.mockResolvedValueOnce(failure(404, 'profile_missing'))
    .mockResolvedValueOnce(failure(503, 'database_unavailable'))
  await expect(accounts.profile()).resolves.toBeNull()
  await expect(accounts.profile()).rejects.toMatchObject({ status: 503 })
})

it('sends CSRF only in the logout header and surfaces a rejection', async () => {
  request.mockResolvedValueOnce(failure(403, 'csrf_invalid'))
  const csrf = crypto.randomUUID()
  await expect(accounts.logout(csrf)).rejects.toMatchObject({ code: 'csrf_invalid' })
  const [path, options] = request.mock.calls[0]
  expect(path).toBe('/api/v1/auth/logout')
  expect(options.headers.get('X-CSRF-Token')).toBe(csrf)
  expect(options.body).toBeUndefined()
})

it('reports an unavailable drive without retrying a rejected target write', async () => {
  request.mockResolvedValueOnce(failure(409, 'drive_unavailable'))
  const csrf = crypto.randomUUID()
  await expect(catalogue.save({
    campaign: 'tcs-india-nqt-2026', version: 1, goal: 'Ninja', skill_focus: null,
  }, csrf)).rejects.toMatchObject({ code: 'drive_unavailable' })
  expect(request).toHaveBeenCalledTimes(1)
  const [path, options] = request.mock.calls[0]
  expect(path).toBe('/api/v1/target')
  expect(options.headers.get('X-CSRF-Token')).toBe(csrf)
  expect(options.credentials).toBe('same-origin')
})

it('handles stale preparation revisions without retrying a rejected plan', async () => {
  const { preparation } = await import('./preparationApi')
  const csrf = crypto.randomUUID()
  const id = crypto.randomUUID()
  request.mockResolvedValueOnce(failure(409, 'plan_conflict'))
  await expect(preparation.accept(id, 1, 20, [crypto.randomUUID()], csrf)).rejects.toMatchObject({
    code: 'plan_conflict', message: expect.stringContaining('Refresh'),
  })
  expect(request).toHaveBeenCalledTimes(1)
  const [path, options] = request.mock.calls[0]
  expect(path).toBe('/api/v1/preparation/' + id)
  expect(options.headers.get('X-CSRF-Token')).toBe(csrf)
  expect(options.body).not.toContain(csrf)
})
