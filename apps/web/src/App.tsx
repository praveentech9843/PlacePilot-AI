import { useCallback, useEffect, useState } from 'react'
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { accounts, ApiError, type Identity, type Profile } from './api'
import { AccountForm, ProfileForm, SignOut } from './Forms'
import { Brand, Dashboard } from './Dashboard'
import { Status } from './Status'
import { Assessment } from './Assessment'
import { DiagnosisScreen } from './Diagnosis'
import { Preparation } from './Preparation'
import { Mentor } from './Mentor'

type Session = { user: Identity; profile: Profile | null }

export function App() {
  const { pathname } = useLocation()
  const [pilot, setPilot] = useState(false)
  useEffect(() => {
    if (window.location.port !== '5176') return
    const controller = new AbortController()
    fetch('/health/mode', { signal: controller.signal, cache: 'no-store' })
      .then(response => response.json())
      .then(mode => setPilot(mode.developer_pilot === true))
      .catch(() => setPilot(false))
    return () => controller.abort()
  }, [])
  useEffect(() => {
    const titles: Record<string, string> = {
      '/register': 'Create account', '/login': 'Sign in', '/profile': 'Profile',
      '/onboarding': 'Complete your profile', '/logout': 'Sign out',
      '/dashboard': 'Your preparation', '/status': 'Service status',
      '/drives': 'Company drives',
    }
    const title = pathname.startsWith('/mentor') ? 'Personal mentor' : pathname.startsWith('/assessment') ? 'Placement assessment' : titles[pathname]
    document.title = (title ?? 'Home') + ' | PlacePilot AI'
    window.scrollTo(0, 0)
    document.querySelector('h1')?.focus()
  }, [pathname])
  return <>
    {pilot && <div className="pilot-banner" role="status">
      <strong>Developer Pilot</strong> · Original practice content awaits independent human review.
    </div>}
    {pathname === '/status' ? <Status /> : <StudentApp />}
  </>
}

function StudentApp() {
  const navigate = useNavigate()
  const [session, setSession] = useState<Session | null>()
  const [failure, setFailure] = useState('')
  const [notice, setNotice] = useState('')
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    let active = true
    async function restore() {
      try {
        const user = await accounts.me()
        const profile = await accounts.profile()
        if (active) setSession({ user, profile })
      } catch (error) {
        if (!active) return
        if (error instanceof ApiError && error.status === 401) setSession(null)
        else setFailure('We couldn’t restore your session. Check your connection and try again.')
      }
    }
    void restore()
    return () => { active = false }
  }, [retry])

  const endSession = useCallback((message: string) => {
    setSession(null)
    setNotice(message)
    navigate('/login', { replace: true, state: { returnTo: window.location.pathname } })
  }, [navigate])

  const privateError = useCallback((error: unknown) => {
    if (error instanceof ApiError && error.status === 401) endSession(error.message)
    else throw error
  }, [endSession])

  useEffect(() => {
    if (!session) return
    let active = true
    async function verifySession() {
      if (document.hidden) return
      try {
        const current = await accounts.me()
        if (active && current.id !== session?.user.id) window.location.reload()
        else if (active && current.csrf_token !== session?.user.csrf_token) {
          setSession(previous => previous && { ...previous, user: current })
        }
      } catch (error) {
        if (active && error instanceof ApiError && error.status === 401) endSession(error.message)
      }
    }
    document.addEventListener('visibilitychange', verifySession)
    window.addEventListener('pageshow', verifySession)
    const timer = window.setInterval(verifySession, 60_000)
    return () => {
      active = false
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', verifySession)
      window.removeEventListener('pageshow', verifySession)
    }
  }, [session])

  const location = useLocation()
  if (session === undefined) return (
    <main className="waiting"><Brand />
      {failure ? <><p role="alert">{failure}</p>
        <button className="btn" onClick={() => { setFailure(''); setRetry(retry + 1) }}>Try again</button>
        <Link to="/status">Service status</Link></> : <p role="status">Restoring your session…</p>}
    </main>
  )

  async function enter(user: Identity) {
    try {
      const profile = await accounts.profile()
      setNotice('')
      setSession({ user, profile })
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) endSession(error.message)
      else {
        setSession(undefined)
        setFailure('Signed in, but your profile couldn’t load. Try again to continue.')
      }
    }
  }

  if (!session) return (
    <Routes>
      <Route path="/login" element={<AccountForm key="login" notice={notice} enter={enter} />} />
      <Route path="/register" element={<AccountForm key="register" register enter={enter} />} />
      <Route path="*" element={<Navigate replace to="/login" state={{ returnTo: location.pathname }} />} />
    </Routes>
  )

  const { user, profile } = session
  const home = profile ? '/dashboard' : '/onboarding'
  const destination = location.state?.returnTo
  const resume = profile && location.pathname === '/login' && typeof destination === 'string'
    && /^\/(assessment(\/[a-f0-9-]+(\/diagnosis)?)?|(preparation|mentor)(\/[a-f0-9-]+)?)$/.test(destination)
  async function save(fields: Profile) {
    try {
      const updated = await accounts.save(fields, user.csrf_token)
      setSession({ user, profile: updated })
      navigate('/dashboard', { replace: true })
    } catch (error) { privateError(error) }
  }

  async function logout() {
    try {
      await accounts.logout(user.csrf_token)
      endSession('You’ve signed out.')
    } catch (error) { privateError(error) }
  }

  return (
    <Routes>
      <Route path="/logout" element={<SignOut logout={logout} home={home} />} />
      <Route path={profile ? '/profile' : '/onboarding'}
        element={<ProfileForm user={user} profile={profile} save={save} />} />
      {profile && <Route path="/dashboard" element={<Dashboard user={user} profile={profile} onError={privateError} />} />}
      {profile && <Route path="/drives" element={<Dashboard user={user} profile={profile} onError={privateError} />} />}
      {profile && <Route path="/assessment/:id?" element={<Assessment key={location.pathname} user={user} profile={profile} onError={privateError} />} />}
      {profile && <Route path="/assessment/:id/diagnosis" element={<DiagnosisScreen key={location.pathname} user={user} onError={privateError} />} />}
      {profile && <Route path="/preparation/:id?" element={<Preparation key={location.pathname} user={user} onError={privateError} />} />}
      {profile && <Route path="/mentor/:id?" element={<Mentor key={location.pathname} user={user} onError={privateError} />} />}
      <Route path="*" element={<Navigate replace to={resume ? destination : home} />} />
    </Routes>
  )
}
