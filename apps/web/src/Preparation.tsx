import { lazy, Suspense, useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, BookOpen, CheckCircle2, Clock3 } from 'lucide-react'
import { ApiError } from './api'
import { Brand } from './Dashboard'
import { sectionNames, type Student } from './assessmentApi'
import { preparation, type Plan, type Practice, type Task } from './preparationApi'
import './preparation.css'

const PythonEditor = lazy(() => import('./PythonEditor'))
type Props = Pick<Student, 'user' | 'onError'>

export function Preparation({ user, onError }: Props) {
  const { id } = useParams()
  const [plan, setPlan] = useState<Plan>()
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const fail = useCallback((error: unknown) => {
    if (error instanceof ApiError && error.status === 401) onError(error)
    else setMessage(error instanceof Error ? error.message : 'Please try again.')
  }, [onError])
  const refresh = useCallback(async () => {
    try {
      const current = await preparation.read(id)
      setPlan(previous => previous && previous.attempt_id === current.attempt_id &&
        (previous.result_version > current.result_version || (previous.revision ?? 0) > (current.revision ?? 0))
        ? previous : current)
      setMessage('')
    }
    catch (error) { fail(error) }
  }, [id, fail])
  useEffect(() => { void refresh() }, [refresh])
  const pending = plan?.tasks.some(task => task.practice.some(p => ['queued', 'running'].includes(p.state)))
  useEffect(() => {
    if (!pending || busy) return
    const timer = window.setInterval(refresh, 5000)
    return () => window.clearInterval(timer)
  }, [pending, refresh, busy])

  async function run(action: () => Promise<Plan | Practice>) {
    if (busy) return
    setBusy(true)
    setMessage('')
    try {
      const result = await action()
      if ('tasks' in result) setPlan(result)
      else await refresh()
    } catch (error) { fail(error) }
    finally { setBusy(false) }
  }

  const token = user.csrf_token
  return <main className="assessment preparation">
    <header className="exam-head"><Brand />
      <div className="action-row">
        {plan && <Link to={'/assessment/' + plan.attempt_id + '/diagnosis'}><ArrowLeft size={18} /> Diagnosis</Link>}
        {plan && <Link to={'/mentor/' + plan.attempt_id}>Mentor</Link>}
        <Link to="/dashboard">Home</Link>
      </div>
    </header>
    {message && <p role="alert" className="notice">{message} <button onClick={refresh}>Refresh</button></p>}
    {!plan ? !message && <p role="status">Loading your preparation…</p> : <>
      <section className="exam-banner">
        <p className="eyebrow">{plan.goal} · Result v{plan.result_version}</p>
        <h1>Your preparation</h1>
        <p>{plan.revision ? 'Your accepted study plan' : 'Choose the skills you want to practise and the time you have available.'}</p>
        {plan.pilot && <p className="action-row">Developer Pilot · AI-authored exercises await human review.</p>}
      </section>
      {plan.revision ? <Progress plan={plan} /> : <Planner key={plan.result_version} plan={plan} busy={busy} accept={(minutes, priorities) =>
        run(() => preparation.accept(plan.attempt_id, plan.result_version, minutes, priorities, token))} />}
      {plan.tasks.map(task => <StudyTask key={task.id} task={task} busy={busy} coding={plan.coding_available}
        update={change => run(() => preparation.update(plan.attempt_id, change, plan.revision!, token))}
        start={() => run(() => preparation.start(plan.attempt_id, task.id, token))}
        submit={(session, answer) => run(() => preparation.submit(plan.attempt_id, task.id, session, answer, token))} />)}
    </>}
  </main>
}

function Planner({ plan, busy, accept }: { plan: Plan; busy: boolean; accept: (minutes: number, priorities: string[]) => void }) {
  const [selected, setSelected] = useState<string[]>([])
  const [minutes, setMinutes] = useState(30)
  const valid = Number.isInteger(minutes) && minutes >= selected.length * 5 && minutes <= 600
  const share = selected.length ? Math.floor(minutes / selected.length) : 0
  return <form className="prep-grid" onSubmit={event => { event.preventDefault(); if (valid && selected.length) accept(minutes, selected) }}>
    <fieldset className="paper" disabled={busy}>
      <legend className="sr-only">Choose improvement priorities</legend>
      <h2><BookOpen size={22} /> Choose priorities</h2>
      {plan.recommendations.map(item => <label className="priority" key={item.finding_id}>
        <input type="checkbox" checked={selected.includes(item.finding_id)} onChange={event =>
          setSelected(event.target.checked ? [...selected, item.finding_id] : selected.filter(id => id !== item.finding_id))} />
        <span><b>{item.skill}</b><small>{sectionNames[item.section]} · {item.available} exercises available</small>
          <span>{item.reason}</span></span>
      </label>)}
    </fieldset>
    <section className="paper plan-choice">
      <h2><Clock3 size={22} /> Study time</h2>
      <label>Available minutes<input type="number" min={5} max={600} required value={minutes}
        onChange={event => setMinutes(Number(event.target.value))} /></label>
      <p role="status">{selected.length} selected · {valid && selected.length ? 'About ' + share + ' minutes per task' : 'Allow at least 5 minutes per task.'}</p>
      {plan.recommendations.filter(p => selected.includes(p.finding_id)).map(p => <p key={p.finding_id}><strong>{p.skill}</strong><br />{p.objective}</p>)}
      <button className="btn" disabled={!selected.length || !valid || busy}>{busy ? 'Saving…' : 'Accept plan'}</button>
    </section>
  </form>
}

function Progress({ plan }: { plan: Plan }) {
  const completed = plan.tasks.filter(t => t.status === 'completed').length
  const remaining = plan.tasks.filter(t => t.status === 'accepted' || t.status === 'postponed')
  const graded = plan.tasks.flatMap(t => t.practice).filter(p => p.state === 'graded')
  const skills = plan.tasks.filter(t => t.practice.some(p => p.state === 'graded')).map(t => t.skill)
  return <div className="brief-grid">
    <section className="paper"><h2><CheckCircle2 size={22} /> Task progress</h2>
      <p>{completed} completed · {remaining.length} pending · {plan.tasks.filter(t => t.status === 'dismissed').length} dismissed</p>
      <progress aria-label="Completed tasks" value={completed} max={plan.tasks.length} />
      <p>{remaining.reduce((sum,t) => sum + t.minutes, 0)} of {plan.budget} minutes remaining · Plan v{plan.revision}</p>
      <p className="subtle">Task completion is self-reported.</p>
    </section>
    <section className="paper"><h2>Practice results</h2>
      {graded.length ? <><p>{graded.filter(p => ['correct','accepted'].includes(p.outcome ?? '')).length} correct out of {graded.length} graded exercises</p>
        <p>{skills.join(' · ')}</p></> : <p>Your graded exercises will appear here.</p>}
    </section>
  </div>
}

type Submission = { choice?: number; code?: string }
type TaskProps = {
  task: Task; busy: boolean; coding: boolean; update: (task: Task) => void
  start: () => void; submit: (session: string, response: Submission) => void
}

function StudyTask({ task, busy, coding, update, start, submit }: TaskProps) {
  const active = task.status === 'accepted'
  const current = task.practice.find(p => ['open','queued','running'].includes(p.state))
  const [editing, setEditing] = useState(false)
  const [activity, setActivity] = useState(task.activity)
  const [minutes, setMinutes] = useState(task.minutes)
  const change = (status: Task['status']) => update({ ...task, status })
  return <section className="paper study-task">
    <div className="exam-row"><h2>{task.skill}</h2><strong>{task.minutes} min · {task.status}</strong></div>
    <p>{task.reason}</p>
    <p><b>Objective</b> · {task.objective}</p>
    <p><b>Activity</b> · {task.activity}</p>
    <p><b>Completion</b> · {task.criteria}</p>
    <div className="action-row">
      <button className="line-action" disabled={busy} onClick={() => {
        setActivity(task.activity)
        setMinutes(task.minutes)
        setEditing(!editing)
      }}>{editing ? 'Close editor' : 'Edit task'}</button>
      {active ? <>
        <button className="line-action" disabled={busy} onClick={() => change('postponed')}>Postpone</button>
        <button className="line-action" disabled={busy} onClick={() => change('completed')}>Mark complete</button>
        <button className="line-action" disabled={busy} onClick={() => change('dismissed')}>Dismiss</button>
      </> : <button className="line-action" disabled={busy} onClick={() => change('accepted')}>Resume task</button>}
      {active && !current && task.available > 0 && <button className="btn" disabled={busy || (task.section === 'A3g' && !coding)}
        onClick={start}>{task.practice.length ? 'Next exercise' : 'Start practice'}</button>}
    </div>
    {editing && <form className="edit-task" onSubmit={event => {
      event.preventDefault()
      update({ ...task, minutes, activity })
      setEditing(false)
    }}>
      <label>Study minutes<input required type="number" min={5} max={600} value={minutes} onChange={e => setMinutes(Number(e.target.value))} /></label>
      <label>Study activity<textarea required maxLength={600} value={activity} onChange={e => setActivity(e.target.value)} /></label>
      <button className="btn" disabled={busy || !activity.trim()}>Save changes</button>
    </form>}
    {task.section === 'A3g' && !coding && <p className="notice">Python practice requires a verified grading worker.</p>}
    {!task.available && !current && <p className="subtle">No fresh exercises available for this skill.</p>}
    {task.practice.map(item => <Exercise key={item.id} item={item} disabled={busy || !active || (item.format === 'coding' && !coding)}
      submit={answer => submit(item.id, answer)} />)}
  </section>
}

function Exercise({ item, disabled, submit }: { item: Practice; disabled: boolean; submit: (answer: Submission) => void }) {
  const [choice, setChoice] = useState<number>()
  const [code, setCode] = useState('')
  const coding = item.format === 'coding'
  function answer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    submit(coding ? { code } : { choice })
  }
  return <section className="exercise">
    <h3>{coding ? 'Python practice' : 'Practice question'}</h3>
    <p className="prompt">{item.prompt ?? 'This exercise is no longer available.'}</p>
    {item.state === 'open' ? <form onSubmit={answer}>
      {coding ? <div inert={disabled}><Suspense fallback={<p>Loading editor…</p>}>
        <PythonEditor value={code} onChange={setCode} />
      </Suspense></div> : <fieldset className="answers" disabled={disabled}>
        <legend className="sr-only">Select an answer</legend>
        {item.options.map((label,index) => <label key={index}><input type="radio" name="choice" checked={choice === index + 1}
          onChange={() => setChoice(index + 1)} />{label}</label>)}
      </fieldset>}
      <button className="btn" disabled={disabled || (coding ? !code.trim() : !choice)}>Submit practice</button>
    </form> : item.state === 'graded' ? <>
      {item.choice && <p>Your response · {item.options[item.choice - 1]}</p>}
      <p><strong>{item.outcome?.replaceAll('_', ' ')}</strong> · {item.explanation}</p>
    </> : item.prompt && <p role="status">{item.state === 'unavailable' ? 'Grading is unavailable. Your response is saved.' : 'Awaiting isolated grading…'}</p>}
  </section>
}
