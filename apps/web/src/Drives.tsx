import { useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowRight, Check, ExternalLink } from 'lucide-react'
import { ApiError, catalogue, type Catalogue, type Drive, type Identity, type Profile } from './api'

type ErrorHandler = (error: unknown) => void

export function useCatalogue(onError: ErrorHandler) {
  const { pathname } = useLocation()
  const [data, setData] = useState<Catalogue>()
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    let active = true
    catalogue.read().then(result => {
      if (active) setData(result)
    }).catch(error => {
      if (!active) return
      if (error instanceof ApiError && error.status === 401) onError(error)
      else setError('The catalogue couldn’t load. Please try again.')
    })
    return () => { active = false }
  }, [pathname, retry, onError])
  function refresh() {
    setData(undefined)
    setError('')
    setRetry(previous => previous + 1)
  }
  return { data, setData, error, refresh }
}

type Props = {
  state: ReturnType<typeof useCatalogue>
  user: Identity
  profile: Profile
  onError: ErrorHandler
  compact?: boolean
}

function driveUrl(drive: Drive, goal?: string) {
  const params = new URLSearchParams({ campaign: drive.campaign, version: String(drive.version) })
  if (goal) params.set('goal', goal)
  return '/drives?' + params
}

function CompanyCard({ drive, data }: { drive: Drive; data: Catalogue }) {
  const saved = data.selection
  const matches = saved?.available && saved.campaign === drive.campaign && saved.version === drive.version
  return <>
    <div className="drive-title"><strong>{drive.company}</strong><h3>{drive.name}</h3></div>
    <p><b>Historical campaign</b> · {drive.title} · Batches {drive.cohort}. <a href={drive.url}>{drive.claims[0].statement}</a>
      {matches && <strong className="saved"> Your target · {saved.goal}</strong>}</p>
    <div className="drive-footer">
      {drive.goals.map(goal => <Link key={goal} to={driveUrl(drive, goal)}
        aria-label={goal + (matches && saved.goal === goal ? ', saved target' : '')}>
        {goal}{matches && saved.goal === goal ? <Check /> : <ArrowRight />}
      </Link>)}
      <Link to={driveUrl(drive)}>View drive pattern <ArrowRight /></Link>
    </div>
  </>
}

export function Drives(props: Props) {
  const { data, error, refresh } = props.state
  const [params] = useSearchParams()
  if (error) return <div role="alert">{error} <button onClick={refresh}>Try again</button></div>
  if (!data) return <p role="status">Loading company drives…</p>
  const { drives, selection } = data
  const active = drives.find(d => d.campaign === selection?.campaign && d.version === selection.version)
  const selected = params.has('campaign')
    ? drives.find(d => d.campaign === params.get('campaign') && String(d.version) === params.get('version'))
    : active ?? drives[0]
  if (!props.compact && selected) {
    const key = selected.campaign + selected.version + params.get('goal')
    return <Details {...props} drive={selected} data={data} key={key} initial={params.get('goal')} />
  }
  return <>
    {!props.compact && <h1 tabIndex={-1}>Company drives</h1>}
    {selection && !selection.available && <p role="status">Your saved {selection.goal} drive was withdrawn. Choose a reviewed version when available.</p>}
    {!drives.length && <p>There are currently no published drives.</p>}
    {!props.compact && drives.length > 0 && <Link to="/drives">See published drives</Link>}
    {drives.map(drive => <CompanyCard key={drive.campaign} drive={drive} data={data} />)}
  </>
}

function Details({ drive, data, initial, user, profile, state, onError }: Props & {
  drive: Drive; data: Catalogue; initial: string | null
}) {
  const navigate = useNavigate()
  const selected = data.selection
  const saved = selected?.available && selected.campaign === drive.campaign && selected.version === drive.version
    ? selected : null
  const [goal, setGoal] = useState(initial && drive.goals.includes(initial) ? initial : saved?.goal ?? '')
  const [skill, setSkill] = useState(saved?.skill_focus && profile.technical_skills.includes(saved.skill_focus)
    ? saved.skill_focus : '')
  const [claim, setClaim] = useState(drive.claims[0].code)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const reference = { campaign: drive.campaign, version: drive.version }
  const issues = data.issues.filter(i => i.campaign === drive.campaign && i.version === drive.version)
  const reported = issues.find(i => i.claim === claim)
  async function submit(event: FormEvent<HTMLFormElement>, report: boolean) {
    event.preventDefault()
    const form = event.currentTarget
    setPending(true)
    setError('')
    setNotice('')
    try {
      if (report) {
        const description = String(new FormData(form).get('description'))
        const issue = await catalogue.report({ ...reference, claim, description }, user.csrf_token)
        state.setData({ ...data, issues: [...data.issues, issue] })
        form.reset()
        setNotice('Your private report was submitted.')
      } else {
        const choice = await catalogue.save({ ...reference, goal, skill_focus: skill || null }, user.csrf_token)
        state.setData({ ...data, selection: { ...choice, available: true } })
        navigate('/dashboard')
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) onError(error)
      else setError(error instanceof Error ? error.message : 'Please try again.')
    } finally { setPending(false) }
  }

  return <div className="details">
    <p className="eyebrow">Historical campaign · {drive.location}</p>
    <h1 tabIndex={-1}>{drive.name}</h1>
    <p>{drive.title} · Graduating batches {drive.cohort} · Version {drive.version}</p>
    <div className="detail-grid">
      <section className="card evidence">
        <h2>Recruitment pattern</h2>
        {drive.claims.map(c => <div key={c.code} className={c.minutes ? 'timing' : 'fact'}>
          <span>{c.statement} <a href={drive.url} title={c.locator} aria-label={'TCS source · ' + c.locator}>
            <ExternalLink size={16} /></a></span>
          {c.minutes && <b>{c.minutes} min</b>}
        </div>)}
        <p>Question counts, marking rules, hiring cutoffs and the interview sequence remain unverified.</p>
        <a href={drive.url}>{drive.publisher} · Official campaign</a>
        <p>Reviewed {new Date(drive.reviewed_on).toLocaleDateString('en-GB', { dateStyle: 'long', timeZone: 'UTC' })}</p>
      </section>
      <section className="card choices">
        <h2>PlacePilot preparation</h2>
        <p>All goals share the integrated pattern. PlacePilot plans to practise both parts. Ninja will be the first complete simulation. Your choice carries no hiring guarantee.</p>
        <form onSubmit={e => submit(e, false)}>
          <fieldset disabled={pending}>
            <legend>Choose your target</legend>
            {drive.goals.map(item => <label className="goal" key={item}>
              <input type="radio" required name="goal" value={item} checked={goal === item}
                onChange={() => setGoal(item)} />{item}{saved?.goal === item && ' · Saved'}
            </label>)}
          </fieldset>
          <label>Skill focus (optional)
            <select value={skill} onChange={e => setSkill(e.target.value)}>
              <option value="">No focus selected</option>
              {profile.technical_skills.map(s => <option key={s}>{s}</option>)}
            </select>
          </label>
          <button className="btn" disabled={!goal || pending}>{pending ? 'Saving…' : 'Confirm target'}</button>
          {error && <p role="alert">{error} <button type="button" onClick={state.refresh}>Refresh catalogue</button></p>}
        </form>
        <div className="inventory">
          <h3>Question bank</h3>
          <p>{drive.inventory.drafted} drafted · {drive.inventory.reviewed} reviewed · {drive.inventory.published} published</p>
          {drive.inventory.original_drafts > 0 && <p>{drive.inventory.original_drafts} original PlacePilot practice drafts await human review.</p>}
          <p>{drive.inventory.assessment_families} available for assessment · {drive.inventory.learning_families} for learning</p>
          {saved && <Link className="btn" to="/assessment">Assessment briefing <ArrowRight /></Link>}
          <p>Content review · {drive.inventory.content_reviewed ? 'Complete' : 'Pending'}</p>
          {drive.inventory.developer_pilot && <p>Developer Pilot · {drive.inventory.assessment_families} original drafts eligible locally</p>}
          <p>PlacePilot scoring policy · {drive.inventory.policy_reviewed ? 'Reviewed' : 'Awaiting review'}</p>
          <p>Evaluator · {drive.inventory.evaluator_available ? 'Available' : 'Unavailable'}</p>
          <p>Grading worker · {drive.inventory.worker_available ? 'Ready' : 'Unavailable'}</p>
          <p>Python runner · {drive.inventory.runner_verified ? 'Local verification recorded' : 'Verification required'}</p>
          <details>
            <summary>PlacePilot practice plan · {Object.values(drive.inventory.per_form).reduce((a,b) => a+b, 0)} questions per form</summary>
            <p>PlacePilot marks · 60 objective + 40 coding. No negative marking.</p>
            <p>Two comparable forms need {drive.inventory.pair_shortage} more eligible families.</p>
            {drive.claims.filter(c => c.code in drive.inventory.sections).map(c =>
              <div className="timing" key={c.code}><span>{c.statement}</span>
                <b>{drive.inventory.sections[c.code]} / {2 * drive.inventory.per_form[c.code]}</b></div>)}
          </details>
        </div>
        <details>
          <summary>Report a source issue</summary>
          <form onSubmit={e => submit(e, true)}>
            <label>Claim<select value={claim} onChange={e => setClaim(e.target.value)}>
              {drive.claims.map(c => <option key={c.code} value={c.code}>{c.code} · {c.locator}</option>)}
            </select></label>
            {reported ? <p>Report status · {reported.status}</p> : <>
              <label>What needs review?<textarea name="description" required maxLength={1000} /></label>
              <button className="btn" disabled={pending}>Submit private report</button>
            </>}
          </form>
        </details>
        {notice && <p role="status">{notice}</p>}
      </section>
    </div>
  </div>
}
