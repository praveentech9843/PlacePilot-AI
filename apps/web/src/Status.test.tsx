// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { Status } from './Status'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('shows loading, an unavailable service and recovery after retry', async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(new Response(null, { status: 503 }))
    .mockResolvedValueOnce(Response.json({ status: 'ready' }))
  vi.stubGlobal('fetch', fetch)
  render(<Status />)
  expect(screen.getByRole('status').textContent).toBe('Checking connection…')
  await screen.findByText('Service unavailable')
  fireEvent.click(screen.getByRole('button'))
  await screen.findByText('Service ready')
  expect(fetch).toHaveBeenCalledWith('/health/ready', expect.any(Object))
})

it('rejects unexpected success payloads', async () => {
  vi.stubGlobal('fetch', () => Response.json({ status: 'live' }))
  render(<Status />)
  await screen.findByText('Service unavailable')
})

it('handles a failed network request', async () => {
  vi.stubGlobal('fetch', () => Promise.reject(new TypeError()))
  render(<Status />)
  await screen.findByText('Service unavailable')
})
