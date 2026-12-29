export type ServiceStatus = 'checking' | 'ready' | 'unavailable'

export async function checkReadiness(signal: AbortSignal): Promise<ServiceStatus> {
  try {
    const response = await fetch('/health/ready', {
      signal: AbortSignal.any([signal, AbortSignal.timeout(6000)]),
      cache: 'no-store',
    })
    if (!response.ok) return 'unavailable'
    const body: unknown = await response.json()
    return body && typeof body === 'object' && 'status' in body && body.status === 'ready'
      ? 'ready'
      : 'unavailable'
  } catch {
    return 'unavailable'
  }
}
