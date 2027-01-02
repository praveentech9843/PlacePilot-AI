import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { BookOpen, ShieldCheck, Sparkles } from 'lucide-react'
import { ApiError } from './api'
import { Brand } from './Dashboard'
import type { Student } from './assessmentApi'
import { mentor, type Exchange, type MentorView, type Proposal, type Question } from './mentorApi'
import './mentor.css'

const status = {
  missing_key: 'Gemini is unavailable. The operator needs to configure a private server key.',
  unsupported_model: 'The configured model is unavailable for coaching.',
  review_required: 'The operator must confirm the provider’s data handling before coaching can start.',
  configured: 'Gemini is configured.',
}

export function Mentor({ user, onError }: Pick<Student, 'user' | 'onError'>) {
  const { id } = useParams()
  const api = useMemo(() => mentor(user.csrf_token), [user.csrf_token])
  const [view, setView] = useState<MentorView>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const generation = useRef(0)
  const fail = useCallback((reason: unknown) => {
    if (reason instanceof ApiError && reason.status === 401) onError(reason)
    else setError(reason instanceof Error ? reason.message : 'Please try again.')
  }, [onError])
  const refresh = useCallback(async () => {
    const ticket = ++generation.current
    try {
      const next = await api.read(id)
      if (ticket === generation.current) {
        setView(next)
        setError('')
      }
    } catch (reason) { fail(reason) }
  }, [api, id, fail])
  useEffect(() => {
    void refresh()
    return () => { generation.current++ }
  }, [refresh])

  async function update(action: () => Promise<unknown>, revoke = false) {
    const ticket = ++generation.current
    setBusy(true)
    setError('')
    if (revoke) setView(undefined)
    try {
      await action()
      if (ticket === generation.current) await refresh()
    } catch (reason) {
      if (ticket === generation.current) {
        if (reason instanceof ApiError && [403, 409].includes(reason.status)) await refresh()
        fail(reason)
      }
    } finally {
      if (ticket === generation.current || ticket + 1 === generation.current) setBusy(false)
    }
  }

  async function earlier(current: MentorView) {
    setBusy(true)
    const ticket = ++generation.current
    try {
      const page = await api.read(current.attempt_id!, current.messages[0].revision)
      if (ticket === generation.current) {
        if (!page.consent || page.revision !== current.revision || page.result_version !== current.result_version) {
          setView(page)
          await refresh()
        } else {
          setView({ ...current, messages: [...page.messages, ...current.messages], more: page.more })
        }
      }
    } catch (reason) { fail(reason) }
    finally { if (ticket === generation.current) setBusy(false) }
  }

  const attempt = view?.attempt_id
  const ready = view?.consent && !view.active && view.provider === 'configured' && attempt
  return <main className="assessment mentor-page">
    <header className="exam-head"><Brand />
      <nav className="action-row" aria-label="Mentor navigation">
        {attempt && <Link to={'/assessment/' + attempt + '/diagnosis'}>Diagnosis</Link>}
        <Link to={attempt ? '/preparation/' + attempt : '/preparation'}>Preparation</Link>
        <Link to="/dashboard">Home</Link>
      </nav>
    </header>
    <section className="exam-banner">
      <p className="eyebrow">{view?.goal ? 'TCS · ' + view.goal + ' · Result v' + view.result_version : 'Placement preparation'}</p>
      <h1>Your personal mentor</h1>
      <p>Explore a skill from your drive, work through an example and choose what to practise next.</p>
    </section>
    {error && <p className="notice" role="alert">{error} <button onClick={refresh}>Refresh</button></p>}
    {!view ? !error && <p role="status">Loading mentor settings…</p> : <>
      <div className="mentor-layout">
        <section className="paper">
          <h2><ShieldCheck size={22} /> Your privacy</h2>
          <p>{status[view.provider]}</p>
          {view.consent ? <>
            <p>Sharing is on for {view.model}. You can stop it at any time.</p>
            <button className="line-action" onClick={() => update(() => api.consent(view, false), true)}>Withdraw consent</button>
          </> : <>
            <p>AI coaching is off. Your preparation plan remains available.</p>
            {view.provider === 'configured' && !view.active && attempt && <Consent view={view} busy={busy}
              enable={() => update(() => api.consent(view, true))} />}
          </>}
          {view.active ? <p className="notice">Mentoring is paused during a timed drive. <Link to="/assessment">Return to drive</Link></p>
            : !attempt && <p>Complete a drive to get personalized guidance. <Link to="/assessment">My drive</Link></p>}
        </section>
        {ready ? <Composer key={view.result_version} view={view} busy={busy}
          send={data => update(() => api.send(view, data))} /> : <section className="paper">
          <h2><BookOpen size={22} /> Study independently</h2>
          {view.skills.length > 0 && <p>{view.skills[0].skill} · {view.skills[0].objective}</p>}
          <Link className="btn" to={attempt ? '/preparation/' + attempt : '/assessment'}>
            {attempt ? 'Open preparation' : 'My drive'}
          </Link>
        </section>}
      </div>
      {view.consent && attempt && view.messages.length > 0 && <section className="paper mentor-history">
        <h2>Conversation history</h2>
        {view.more && <button disabled={busy} className="line-action" onClick={() => earlier(view)}>Load earlier messages</button>}
        {view.messages.map(message => <Answer key={message.revision} message={message} view={view} busy={busy}
          decide={(proposal, accept) => update(() => api.decide(view, proposal, accept))} />)}
      </section>}
    </>}
  </main>
}

function Consent({ view, busy, enable }: { view: MentorView; busy: boolean; enable: () => void }) {
  const [agreed, setAgreed] = useState(false)
  return <>
    <p>Google Gemini ({view.model}) receives your company, target, finalized marks, skill observations, plan timing and status,
      practice totals, study preferences, learning request and recent coaching context.</p>
    <p>Your original message stays here. The server extracts a topic and learning goal. Avoid personal details.
      Google’s paid service may retain requests for safety checks. Withdrawal stops future sharing and hides history.</p>
    <a href="https://ai.google.dev/gemini-api/terms" target="_blank" rel="noreferrer">Google Gemini terms</a>
    <label className="mentor-agreement"><input type="checkbox" checked={agreed} onChange={e => setAgreed(e.target.checked)} />
      I’m at least 18 and agree to share this information with Gemini for coaching.</label>
    <button className="btn" disabled={!agreed || busy} onClick={enable}>Enable AI coaching</button>
  </>
}

function Composer({ view, busy, send }: { view: MentorView; busy: boolean; send: (data: Question) => void }) {
  const [selected, setSelected] = useState(view.skills[0].finding_id)
  const [question, setQuestion] = useState('')
  const skill = view.skills.find(s => s.finding_id === selected) ?? view.skills[0]
  const prompts = [
    skill.priority === 'practice' ? 'What difficulties did this drive show?' : 'Explain the fundamentals.',
    'Can you give me another example?',
    view.plan_revision ? 'How should I adjust my study plan?' : 'Which practice activity should I try?',
  ]
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    send({ finding_id: skill.finding_id, question: question.trim(), style: String(fields.get('style')),
      minutes: Number(fields.get('minutes')) })
  }
  return <form className="paper" onSubmit={submit}>
    <h2><Sparkles size={22} /> Ask about a skill</h2>
    <label>Skill<select aria-label="Skill" value={skill.finding_id} onChange={e => setSelected(e.target.value)}>
      {view.skills.map(item => <option key={item.finding_id} value={item.finding_id}>{item.skill}</option>)}
    </select></label>
    <p className="subtle">{skill.reason}</p>
    <div className="mentor-settings">
      <label>Study minutes<input name="minutes" type="number" min="5" max="600" defaultValue={30} required /></label>
      <label>Explanation style<select name="style"><option>step by step</option><option>brief</option><option>example first</option></select></label>
    </div>
    <div className="mentor-prompts">{prompts.map(prompt => <button type="button" key={prompt}
      onClick={() => setQuestion(prompt)}>{prompt}</button>)}</div>
    <label>Learning question<input value={question} onChange={e => setQuestion(e.target.value)} maxLength={480}
      placeholder="How do I approach this skill?" required /></label>
    <button className="btn" disabled={busy || !question.trim()}>{busy ? 'Working…' : 'Ask mentor'}</button>
    {busy && <p role="status">Checking your evidence and preparing guidance…</p>}
  </form>
}

function Answer({ message, view, busy, decide }: {
  message: Exchange; view: MentorView; busy: boolean; decide: (change: Proposal, accept: boolean) => void
}) {
  const proposal = message.suggestion
  const [activity, setActivity] = useState(proposal?.activity ?? '')
  const [minutes, setMinutes] = useState(proposal?.minutes ?? 5)
  const diagnosis = '/assessment/' + view.attempt_id + '/diagnosis'
  return <article className="mentor-answer">
    <p className="mentor-question">{message.question}</p>
    <h3>AI guidance</h3>
    <p>{message.explanation}</p>
    <p><strong>Teaching example</strong> · {message.example}</p>
    <p className="subtle">{message.limitations}</p>
    <ul>{message.actions.map((action, index) => <li key={index}>{action}</li>)}</ul>
    <aside aria-label="Evidence from your drive">
      <h3>Observed evidence</h3>
      {message.evidence.map(item => <div key={item.finding_id}>
        <Link to={diagnosis + '#finding-' + item.finding_id}>{item.skill}</Link>
        <p>{item.reason}</p>
        {Object.entries(item.practice).map(([outcome, count]) => <span key={outcome}>{count} {outcome.replaceAll('_', ' ')} · </span>)}
      </div>)}
      <Link to={'/preparation/' + view.attempt_id}>Open skill practice</Link>
    </aside>
    {proposal && <section className="mentor-suggestion">
      <h3>Suggested change · {proposal.skill}</h3>
      <p>{proposal.minutes} minutes · {proposal.activity}</p>
      {proposal.status !== 'pending' ? <p>Suggestion {proposal.status}</p> :
        <form onSubmit={e => { e.preventDefault(); decide({ ...proposal, minutes, activity }, true) }}>
          {view.plan_revision === proposal.plan_revision ? <>
            <label>Activity<textarea value={activity} onChange={e => setActivity(e.target.value)} maxLength={600} required /></label>
            <label>Minutes<input type="number" min="5" max="600" value={minutes}
              onChange={e => setMinutes(Number(e.target.value))} required /></label>
            <button className="btn" disabled={busy || !activity.trim()}>Accept change</button>
          </> : <p>The plan has changed. Request a new suggestion for the current version.</p>}
          <button type="button" className="line-action" disabled={busy} onClick={() => decide(proposal, false)}>Dismiss</button>
        </form>}
    </section>}
  </article>
}
