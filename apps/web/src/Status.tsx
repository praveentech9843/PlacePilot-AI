import { useEffect, useState } from 'react'
import { checkReadiness, type ServiceStatus } from './api'

const messages: Record<ServiceStatus, string> = {
  checking: 'Checking connection…',
  ready: 'Service ready',
  unavailable: 'Service unavailable',
}

export function Status() {
  const [status, setStatus] = useState<ServiceStatus>('checking')

  useEffect(() => {
    if (status !== 'checking') return
    const controller = new AbortController()
    void checkReadiness(controller.signal).then(result => {
      if (!controller.signal.aborted) setStatus(result)
    })
    return () => controller.abort()
  }, [status])

  return (
    <main className="grid min-h-dvh place-items-center bg-ivory px-6 text-forest">
      <div className="text-center">
        <h1 className="font-display text-5xl tracking-tight sm:text-7xl">PlacePilot AI</h1>
        <div className="mx-auto my-7 h-0.5 w-16 bg-champagne" />
        <p role="status">{messages[status]}</p>
        <button
          className="mt-5 rounded-full bg-forest px-6 py-3 text-ivory focus-visible:outline-2 focus-visible:outline-offset-4 disabled:opacity-70"
          disabled={status === 'checking'}
          onClick={() => setStatus('checking')}
        >
          Check again
        </button>
      </div>
    </main>
  )
}
