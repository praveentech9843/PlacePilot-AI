import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowRight, CheckCircle2, Clock3, LockKeyhole, Maximize, RefreshCw, ShieldCheck } from 'lucide-react'
import { Brand } from './Dashboard'
import { ApiError, catalogue, type Catalogue } from './api'
import { attemptApi, dateLabel, history, sectionNames, start, type AttemptApi, type History,
  type Outcome, type Report, type Snapshot, type Student } from './assessmentApi'
import { Exam, enterFullscreen } from './Exam'
import './assessment.css'

export function Assessment({ user, profile, onError }: Student) {
  const { id } = useParams()
  const navigate = useNavigate()
  const api = useMemo(() => attemptApi(id ?? '', user.csrf_token), [id, user.csrf_token])
  const [brief, setBrief] = useState<{ catalogue: Catalogue; history: History }>()
  const [snapshot, setSnapshot] = useState<Snapshot>()
  const [failure, setFailure] = useState('')
  const [busy, setBusy] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const fail = useCallback((error: unknown) => {
    if (error instanceof ApiError && error.status === 401) onError(error)
    else setFailure(error instanceof Error ? error.message : 'Check your connection and try again.')
  }, [onError])

  useEffect(() => {
    let live = true
    async function load() {
      try {
        if (id) {
          const data = await api.resume()
          if (live) setSnapshot(data)
        } else {
          const [data, list] = await Promise.all([catalogue.read(), history()])
          if (live) setBrief({ catalogue: data, history: list })
        }
      } catch (error) { if (live) fail(error) }
    }
    void load()
    return () => { live = false }
  }, [api, id, fail, refresh])

  async function begin() {
    if (busy) return
    setBusy(true)
    enterFullscreen()
    try {
      const attempt = await start(user.csrf_token)
      navigate('/assessment/' + attempt.id, { replace: true })
    } catch (error) {
      if (document.fullscreenElement) void document.exitFullscreen()
      fail(error)
    } finally { setBusy(false) }
  }

  if (snapshot?.section) {
    return <Exam key={snapshot.section.ordinal} snapshot={snapshot} section={snapshot.section}
      api={api} update={setSnapshot} onError={onError} />
  }
  return <main className="assessment">
    <header className="exam-head"><Brand /><div className="action-row">
      {id && <Link to="/assessment">My drive</Link>}
      <Link to="/drives">Company drives</Link><Link to="/dashboard">Home</Link>
    </div></header>
    {failure ? <section className="paper"><h1>Check your drive</h1><p role="alert">{failure}</p>
      <button className="btn" onClick={() => { setFailure(''); setBrief(undefined); setRefresh(refresh + 1) }}>Try again</button>
    </section> : snapshot ? <Submission api={api} snapshot={snapshot} skills={profile.technical_skills} onError={onError} />
    : brief ? <Briefing data={brief.catalogue} list={brief.history} busy={busy} begin={begin}
      reload={() => { setBrief(undefined); setRefresh(refresh + 1) }} />
    : <p role="status">Checking your drive…</p>}
  </main>
}

function Briefing({ data, list, busy, begin, reload }: {
  data: Catalogue; list: History; busy: boolean; begin: () => void; reload: () => void
}) {
  const choice = data.selection
  const drive = data.drives.find(d => d.campaign === choice?.campaign && d.version === choice.version)
  const active = list.attempts.find(a => a.state === 'active')
  const inventory = drive?.inventory
  const sum = (values: Record<string, number>) => Object.values(values).reduce((total, n) => total + n, 0)
  return <>
    {drive && inventory && choice ? <>
      <section className="exam-banner">
        <p className="eyebrow">Assessment briefing · {drive.company}</p>
        <h1>{choice.goal} practice drive</h1>
        <p>{drive.name} · Historical campaign<br />{drive.title} · {drive.cohort}</p>
        <div className="action-row"><Clock3 size={19} /> {sum(inventory.minutes)} minutes · {sum(inventory.per_form)} questions · 100 marks</div>
      </section>
      <div className="brief-grid">
        <section className="paper"><h2>Section plan</h2>
          <table><thead><tr><th>Section</th><th>Questions</th><th>Minutes</th></tr></thead>
            <tbody>{Object.entries(inventory.per_form).map(([key, count]) =>
              <tr key={key}><th scope="row">{sectionNames[key]}</th><td>{count}</td><td>{inventory.minutes[key]}</td></tr>)}</tbody></table>
          <h3>PlacePilot scoring</h3>
          <p>Each correct objective answer earns 1 mark. Wrong and blank answers earn 0. Each coding task earns up to 20 marks based on the share of private checks passed. No negative marking.</p>
          <p className="subtle">{inventory.policy_version} · {inventory.policy_reviewed ? 'Reviewed' : 'Proposed'} practice policy</p>
          {inventory.developer_pilot && <div className="notice">
            <strong>Developer Pilot · {inventory.assessment_enabled && !list.blockers.length ? 'Ready' : 'Waiting'}</strong>
            <p>{inventory.assessment_families} eligible drafts · {inventory.pair_shortage} missing families</p>
            <p>Evaluator {inventory.evaluator_available ? 'ready' : 'unavailable'} · Runner {inventory.runner_verified ? 'verified' : 'unverified'} · Worker {inventory.worker_available ? 'ready' : 'unavailable'}</p>
            <p>PlacePilot practice only. Human review is pending. This exercise carries no TCS endorsement or hiring eligibility.</p>
          </div>}
        </section>
        <section className="paper"><h2>Before you begin</h2>
          <p>The server clock keeps running through refreshes and disconnections. Finishing early forfeits unused time. Each section locks when finished or timed out. The last deadline submits automatically.</p>
          <p>Wait for saves before leaving. Resume from My drive in the same session. To switch sessions, sign out of the first one or wait for it to expire.</p>
          <h3><ShieldCheck /> Strict drive</h3>
          <p>Allow fullscreen when prompted. Exits, tab changes, interruptions and session conflicts are recorded as observations. They carry no automatic penalty.</p>
          {active ? <Link className="btn" to={'/assessment/' + active.id} onClick={enterFullscreen}>Resume assessment <ArrowRight /></Link> : <>
            {!inventory.assessment_enabled && !list.blockers.length && <p role="alert">Availability changed. Recheck before starting.</p>}
            {list.blockers.length > 0 && <div className="notice"><strong><LockKeyhole size={16} /> Start locked</strong>
              <ul>{list.blockers.map(reason => <li key={reason}>{new ApiError(409, reason).message}
                {reason === 'inventory_shortage' && inventory.pair_shortage > 0 && ' Missing ' + inventory.pair_shortage + ' eligible families.'}</li>)}</ul>
            </div>}
            <div className="action-row"><button className="btn" disabled={busy || !!list.blockers.length || !inventory.assessment_enabled}
              onClick={begin}><Maximize />{busy ? 'Starting…' : 'Start assessment'}</button>
              <button className="line-action" disabled={busy} onClick={reload}><RefreshCw /> Recheck</button></div>
          </>}
        </section>
      </div>
    </> : <section className="paper"><h1>Prepare for your drive</h1><p>Select an available campaign and preparation target to see your briefing.</p>
      <Link className="btn" to="/drives">Choose target</Link></section>}
    <section className="paper"><h2>Assessment history</h2>
      {!list.attempts.length && <p>Your submitted and in-progress drives will appear here.</p>}
      {list.attempts.map(entry => <Link className="history-row" key={entry.id} to={'/assessment/' + entry.id}>
        <span><b>{entry.goal}</b> · {dateLabel(entry.started_at)}</span>
        <span>{entry.state === 'active' ? 'Resume' : entry.state === 'evaluated' ? 'View results' : entry.state} <ArrowRight /></span>
      </Link>)}
    </section>
  </>
}

type ResultProps = { api: AttemptApi; snapshot: Snapshot; skills: string[]; onError: Student['onError'] }

function Submission({ api, snapshot, skills, onError }: ResultProps) {
  const [outcome, setOutcome] = useState<Outcome>()
  const [error, setError] = useState(false)
  const receipt = snapshot.receipt
  useEffect(() => {
    if (document.fullscreenElement) void document.exitFullscreen()
    if (!receipt) return
    let live = true
    let timer: number
    async function check() {
      try {
        const result = await api.result()
        if (!live) return
        setOutcome(result)
        setError(false)
        if (result.status === 'evaluated') return
      } catch (cause) {
        if (!live) return
        if (cause instanceof ApiError && cause.status === 401) return onError(cause)
        setError(true)
      }
      timer = window.setTimeout(check, 5000)
    }
    void check()
    return () => { live = false; window.clearTimeout(timer) }
  }, [api, receipt, onError])
  if (!receipt) return <section className="paper"><h1>Drive {snapshot.state}</h1><p>This attempt ended without grading.</p></section>
  return <>
    {outcome?.result ? <Results report={outcome.result} snapshot={snapshot} />
      : <section className="paper"><p className="eyebrow">Submission received</p>
        <h1>{snapshot.goal} practice drive</h1>
        <p role="status">{error ? 'Connection interrupted. Rechecking your result…' :
          outcome?.status === 'unavailable' ? 'Grading needs operator attention. Your submission is safe.' :
          'Grading is pending. This page checks automatically. You can also return through My drive.'}</p>
      </section>}
    <section className="paper"><h2><CheckCircle2 /> Submission receipt</h2>
      <p>{dateLabel(receipt.submitted_at)} · {receipt.reason === 'deadline' ? 'Automatic submission' : 'Submitted'} · Revision {receipt.revision}</p>
      <p className="subtle">{receipt.id}</p>
    </section>
    {outcome?.result && <Reflection api={api} skills={skills} snapshot={snapshot} onError={onError} />}
  </>
}

function Results({ report, snapshot }: { report: Report; snapshot: Snapshot }) {
  return <>
    <section className="exam-banner score-banner">
      <div><p className="eyebrow">Practice results</p><h1>{snapshot.goal} · {Number(report.marks)} / 100</h1>
        <p>{Number(report.percentage)}% · {dateLabel(snapshot.started_at)}</p></div>
      <p>{report.totals.correct} correct · {report.totals.incorrect} incorrect · {report.totals.unanswered} unanswered</p>
    </section>
    <section className="paper"><div className="action-row">
      <Link className="btn" to={'/assessment/' + snapshot.id + '/diagnosis'}>View diagnosis <ArrowRight /></Link>
      <span>Explore the evidence behind your results and choose a practice priority.</span>
    </div></section>
    <section className="paper"><h2>Section performance</h2>
      {Object.entries(report.sections).map(([key, evidence]) => <div className="score-row" key={key}>
        <div><b>{sectionNames[key]}</b><p>{evidence.correct} correct · {evidence.incorrect} incorrect · {evidence.unanswered} unanswered</p></div>
        <meter aria-label={sectionNames[key]} value={Number(evidence.marks)} max={evidence.maximum} />
        <strong>{Number(evidence.marks)} / {evidence.maximum}</strong>
      </div>)}
      <p className="subtle">Partially solved coding tasks count as incorrect and retain earned marks. {report.policy} · Result v{report.version}</p>
      <details><summary>Skill observations</summary>
        {[...report.skills].sort((a, b) => a.section.localeCompare(b.section) || a.skill.localeCompare(b.skill)).map(s => <div className="history-row" key={s.section + s.skill}>
          <div><b>{s.skill}</b><p>{s.correct} correct · {s.incorrect} incorrect · {s.unanswered} unanswered</p></div>
          <b>{Number(s.marks)} / {s.maximum}</b>
        </div>)}
      </details>
    </section>
    <section className="paper"><h2>Progression pending</h2>
      <p>PlacePilot’s proposed v1 pathway awaits approval. It would suggest interview preparation at 60/100 or above and diagnosis with focused preparation below 60. You can review your evidence at any score.</p>
      <p>This practice proposal carries no official TCS cutoff and makes no hiring prediction.</p>
    </section>
  </>
}

function Reflection({ api, skills, snapshot, onError }: ResultProps) {
  const [fields, setFields] = useState<{ skill: string; notes: string }>()
  const [status, setStatus] = useState('')
  const [saving, setSaving] = useState(false)
  useEffect(() => {
    let live = true
    api.notes().then(data => {
      if (live) setFields(data ?? { skill: snapshot.skill_focus || skills[0] || '', notes: '' })
    }).catch(error => {
      if (live && error.status === 401) onError(error)
      else if (live) setStatus('Couldn’t load notes. Refresh to retry.')
    })
    return () => { live = false }
  }, [api, snapshot, skills, onError])
  async function save() {
    if (!fields) return
    setSaving(true)
    try { await api.reflect(fields); setStatus('Reflection saved.') }
    catch (error) {
      if (error instanceof ApiError && error.status === 401) onError(error)
      else setStatus('Couldn’t save. Check your skill and connection.')
    } finally { setSaving(false) }
  }
  return <details className="paper reflection">
    <summary>Interview preparation & reflection</summary>
    <p>Optional private notes. These have no effect on your assessment score.</p>
    {fields && <fieldset disabled={saving}>
      <label>Skill focus<select value={fields.skill} onChange={e => { setFields({ ...fields, skill: e.target.value }); setStatus('') }}>
        {[...new Set([snapshot.skill_focus, ...skills, fields.skill])].filter(Boolean).map(skill =>
          <option key={skill} value={skill!}>{skill}</option>)}
      </select></label>
      <p>Choose a project that used this skill. Explain your decision, a trade-off and how you checked the outcome. What would you explain differently next time?</p>
      <label>My reflection<textarea maxLength={3000} value={fields.notes}
        onChange={e => { setFields({ ...fields, notes: e.target.value }); setStatus('') }} /></label>
      <button className="btn" disabled={!fields.skill} onClick={save}>{saving ? 'Saving…' : 'Save reflection'}</button>
    </fieldset>}
    <p role="status">{status}</p>
  </details>
}
