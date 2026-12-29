import { useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Eye, EyeOff, X } from 'lucide-react'
import { accounts, type Identity, type Profile } from './api'
import { Brand } from './Dashboard'

function Frame({ children }: { children: ReactNode }) {
  return <main className="account">
    <div className="account-photo" aria-hidden="true">
      <div><span className="eyebrow">Your placement journey</span>
        <p>Your next opportunity starts here.</p>
        Prepare for your target company, one round at a time.
      </div>
    </div>
    <section className="panel"><Brand />{children}</section>
  </main>
}

function Submit({ label, children, action }: {
  label: string; children: ReactNode; action: (data: FormData) => Promise<void>
}) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const values = new FormData(event.currentTarget)
    setPending(true)
    setError('')
    try {
      await action(values)
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Please try again.')
    } finally { setPending(false) }
  }
  return <form onSubmit={submit} aria-busy={pending}>
    {children}
    {error && <p role="alert">{error}</p>}
    <button className="btn" disabled={pending}>{pending ? 'Please wait…' : label}<ArrowRight /></button>
  </form>
}

function field(data: FormData, key: string) {
  const value = String(data.get(key) ?? '').trim()
  if (!value) throw new Error('Complete each required field before continuing.')
  return value
}

export function AccountForm({ register, notice, enter }: {
  register?: boolean; notice?: string; enter: (user: Identity) => Promise<void>
}) {
  const [visible, setVisible] = useState(false)
  async function submit(data: FormData) {
    const password = String(data.get('password'))
    if (register && !password.trim()) throw new Error('Your password must include more than spaces.')
    const user = await accounts.authenticate(field(data, 'email'), password,
      register ? field(data, 'full_name') : undefined)
    await enter(user)
  }
  return <Frame>
    <h1 tabIndex={-1}>{register ? 'Create your account' : 'Welcome back'}</h1>
    <p>{register ? 'We use your name and email for your student account. Your password is stored as a secure hash.'
      : 'Sign in to continue your placement preparation.'}</p>
    {notice && <p role="status">{notice}</p>}
    <Submit label={register ? 'Create account' : 'Sign in'} action={submit}>
      {register && <label>Full name<input name="full_name" autoComplete="name" required maxLength={120} /></label>}
      <label>Email address<input name="email" type="email" required maxLength={254} autoComplete="email" /></label>
      <div>
        <label htmlFor="password">Password</label>
        <div className="password">
          <input name="password" type={visible ? 'text' : 'password'} required id="password"
            minLength={register ? 12 : 1} maxLength={128} aria-describedby={register ? 'hint' : undefined}
            autoComplete={register ? 'new-password' : 'current-password'} />
          <button type="button" aria-label={visible ? 'Hide password' : 'Show password'}
            onClick={() => setVisible(!visible)}>{visible ? <EyeOff /> : <Eye />}</button>
        </div>
        {register && <small id="hint">Use 12 to 128 characters.</small>}
      </div>
    </Submit>
    <p className="switch">{register ? 'Already registered? ' : 'New to PlacePilot AI? '}
      <Link to={register ? '/login' : '/register'}>{register ? 'Sign in' : 'Create an account'}</Link>
    </p>
  </Frame>
}

export function ProfileForm({ user, profile, save }: {
  user: Identity; profile: Profile | null; save: (profile: Profile) => Promise<void>
}) {
  const [skills, setSkills] = useState(profile?.technical_skills ?? [])
  const [draft, setDraft] = useState('')
  const [skillError, setSkillError] = useState('')
  function combine() {
    const additions = draft.split(',').map(item => item.trim()).filter(Boolean)
    const next = [...skills, ...additions]
    if (next.length > 50 || next.some(item => item.length > 64)) {
      throw new Error('Enter up to 50 skills with 64 characters or fewer each.')
    }
    if (new Set(next.map(item => item.toLowerCase())).size !== next.length) {
      throw new Error('Enter each skill only once.')
    }
    return next
  }
  function add() {
    try {
      setSkills(combine())
      setDraft('')
      setSkillError('')
    } catch (error) { if (error instanceof Error) setSkillError(error.message) }
  }
  return <Frame>
    <h1 tabIndex={-1}>{profile ? 'Edit your profile' : 'Complete your profile'}</h1>
    <p className="break-words">{user.full_name} · {user.email}</p>
    <Submit label={profile ? 'Save changes' : 'Continue to dashboard'} action={async data => {
      await save({
        college_name: field(data, 'college_name'), degree: field(data, 'degree'),
        department: field(data, 'department'), graduation_year: Number(data.get('graduation_year')),
        technical_skills: combine(),
      })
    }}>
      <label>College name<input required name="college_name" defaultValue={profile?.college_name} maxLength={200} /></label>
      <div className="row">
        <label>Degree<input required name="degree" defaultValue={profile?.degree} maxLength={100} /></label>
        <label>Graduation year<input required type="number" name="graduation_year"
          min={1900} max={2100} defaultValue={profile?.graduation_year} /></label>
      </div>
      <label>Department or branch<input required name="department" defaultValue={profile?.department} maxLength={120} /></label>
      <div>
        <label htmlFor="skills">Technical skills <small>(optional)</small></label>
        <div className="skill-entry">
          <input id="skills" value={draft} placeholder="Add a skill" aria-describedby="skill-hint"
            onChange={event => { setDraft(event.target.value); setSkillError('') }}
            onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); add() } }} />
          <button type="button" disabled={!draft.trim()} onClick={add}>Add</button>
        </div>
        <small id="skill-hint">Separate multiple skills with commas.</small>
        {skillError && <p role="alert">{skillError}</p>}
        <div className="skills">{skills.map(skill => <button type="button" key={skill}
          aria-label={'Remove ' + skill} onClick={() => { setSkills(skills.filter(item => item !== skill)); setSkillError('') }}>
          {skill}<X size={16} /></button>)}</div>
      </div>
    </Submit>
    <div className="switch">{profile && <Link to="/dashboard">Cancel</Link>} <Link to="/logout">Sign out</Link></div>
  </Frame>
}

export function SignOut({ home, logout }: { home: string; logout: () => Promise<void> }) {
  return <Frame>
    <h1 tabIndex={-1}>Sign out?</h1>
    <p>You’ll need to sign in again to access your profile on this device.</p>
    <Submit label="Sign out" action={logout}>{null}</Submit>
    <div className="switch"><Link to={home}>Stay signed in</Link></div>
  </Frame>
}
