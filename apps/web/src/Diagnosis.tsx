import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { ArrowLeft, BookOpen, Clock3, Code2, Flag, Sparkles } from 'lucide-react'
import { Brand } from './Dashboard'
import { ApiError } from './api'
import { attemptApi, dateLabel, sectionNames, type AttemptApi, type Diagnosis,
  type Finding, type Student } from './assessmentApi'
import './diagnosis.css'

type Props = Pick<Student, 'user' | 'onError'>

export function DiagnosisScreen({ user, onError }: Props) {
  const { id = '' } = useParams()
  const api = useMemo(() => attemptApi(id, user.csrf_token), [id, user.csrf_token])
  const [report, setReport] = useState<Diagnosis>()
  const [failure, setFailure] = useState('')
  const { hash } = useLocation()
  useEffect(() => {
    if (!report || !hash.startsWith('#finding-')) return
    const element = document.getElementById(hash.slice(1))
    if (element instanceof HTMLDetailsElement) {
      element.open = true
      element.scrollIntoView({ block: 'start' })
      element.querySelector('summary')?.focus()
    }
  }, [report, hash])
  useEffect(() => {
    let active = true
    api.diagnosis().then(data => {
      if (active) setReport(data)
    }).catch(error => {
      if (!active) return
      if (error instanceof ApiError && error.status === 401) onError(error)
      else setFailure(error instanceof Error ? error.message : 'Unable to load the diagnosis.')
    })
    return () => { active = false }
  }, [api, onError])
  return <main className="assessment diagnosis">
    <header className="exam-head"><Brand />
      <Link to={'/assessment/' + id}><ArrowLeft size={18} /> Back to results</Link>
    </header>
    {failure ? <section className="paper"><h1>Diagnosis unavailable</h1><p role="alert">{failure}</p></section>
      : report ? <Overview report={report} api={api} onError={onError} />
      : <p role="status">Checking your submitted evidence…</p>}
  </main>
}

const groups = [
  { title: 'Practice priorities', icon: BookOpen, kinds: ['practice', 'isolated'],
    empty: 'No incorrect answers met the practice criteria.' },
  { title: 'Observed strengths', icon: Sparkles, kinds: ['strength'],
    empty: 'No skill had three answered families with all answers correct.' },
  { title: 'Coding performance', icon: Code2, kinds: ['coding'], empty: 'No coding evidence available.' },
  { title: 'Completion and pacing', icon: Clock3, kinds: ['completion'],
    empty: 'All sections were answered and closed before their deadlines.' },
  { title: 'Answer changes', icon: Flag, kinds: ['changes'], empty: 'No changes between saved answers were recorded.' },
  { title: 'Insufficient evidence', icon: BookOpen, kinds: ['insufficient'],
    empty: 'Each objective skill has at least three answered families.' },
]

function Overview({ report, api, onError }: { report: Diagnosis; api: AttemptApi; onError: Props['onError'] }) {
  const { id } = useParams()
  const repeated = report.findings.filter(f => f.kind === 'practice')
  const expired = report.findings.filter(f => f.expired).length
  return <>
    <section className="exam-banner">
      <p className="eyebrow">{report.goal} · {dateLabel(report.started_at)}</p>
      <h1>Assessment diagnosis</h1>
      <p>{Number(report.marks)} / 100 · {report.correct} correct · {report.incorrect} incorrect · {report.unanswered} unanswered</p>
      <p className="action-row">Result v{report.result_version} · {expired === 1 ? '1 section reached its deadline' : expired + ' sections reached their deadline'}</p>
    </section>
    <section className="paper">
      <h2>Where to focus first</h2>
      <div className="action-row">
        <Link className="btn" to={'/preparation/' + id}>Open preparation</Link>
        <Link className="line-action" to={'/mentor/' + id}>Ask your mentor</Link>
      </div>
      <p>{repeated.length ? 'Start with the skills showing the most incorrect answers. Review your reasoning one step at a time.'
        : 'Use the observations below to decide what to practise next.'}</p>
      <p className="subtle">Provisional PlacePilot rule · At least three answered families and two incorrect answers suggest a practice priority. This rule awaits review. A single drive gives limited evidence.</p>
      {report.developer_pilot && <p className="notice">Developer Pilot · Skill labels and original practice items await independent human review.</p>}
      <nav className="action-row" aria-label="Diagnosis sections">
        {groups.map((group, index) => <a key={group.title} href={'#group-' + index}>{group.title}</a>)}
      </nav>
    </section>
    {groups.map(({ title, icon: Icon, kinds, empty }, index) => {
      const list = report.findings.filter(f => kinds.includes(f.kind))
      if (index === 0) list.sort((a,b) => incorrect(b) - incorrect(a))
      return <section className="paper" id={'group-' + index} key={title}>
        <h2><Icon size={23} />{title}</h2>
        {!list.length && <p>{empty}</p>}
        {list.map(f => <FindingRow key={f.id} finding={f} api={api} onError={onError} />)}
      </section>
    })}
    <p className="subtle">{report.rule} · Practice observations for this result only.</p>
  </>
}

function incorrect(f: Finding) {
  return f.items.filter(item => item.outcome === 'incorrect').length
}

function FindingRow({ finding, api, onError }: { finding: Finding; api: AttemptApi; onError: Props['onError'] }) {
  const [notes, setNotes] = useState(finding.feedback)
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState('')
  const missed = finding.items.filter(item => item.outcome === 'unanswered').length
  const title = finding.skill ?? sectionNames[finding.section]
  const changes = finding.items.reduce((total, item) => total + item.changes, 0)
  const count = finding.kind === 'changes' ? changes + ' changes' :
    (finding.evidence_count - missed - incorrect(finding)) + ' correct · ' + incorrect(finding) + ' incorrect · ' + missed + ' unanswered'
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    const kind = fields.get('kind') === 'dispute' ? 'dispute' : 'context'
    setBusy(true)
    setStatus('')
    try {
      const saved = await api.feedback(finding.id, { kind, body: String(fields.get('body')) })
      setNotes(previous => previous.some(n => n.kind === saved.kind && n.body === saved.body) ? previous : [...previous, saved])
      form.reset()
      setStatus(kind === 'dispute' ? 'Dispute recorded.' : 'Context saved.')
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) onError(error)
      else setStatus(error instanceof Error ? error.message : 'Unable to save your note.')
    } finally { setBusy(false) }
  }
  return <details className="finding" id={'finding-' + finding.id}>
    <summary>
      <span>{title} <small>{finding.skill && sectionNames[finding.section]}</small></span>
      <span>{count}{notes.some(n => n.kind === 'dispute') && ' · Disputed'}</span>
    </summary>
    <div className="finding-body">
      <p>{finding.interpretation}</p>
      <p><strong>Suggested next step</strong> · {finding.priority}</p>
      <p className="subtle">{finding.uncertainty}</p>
      <h3>Evidence · {finding.evidence_count} {finding.evidence_count === 1 ? 'item' : 'items'}</h3>
      <ul>{finding.items.map(item => <li key={item.position}>
        <span>{finding.section === 'A3g' ? 'Task' : 'Question'} {item.position} · {item.outcome}</span>
        <span>{Number(item.marks)} / {item.maximum} marks</span>
        <span>{item.revision === null ? 'No saved response' : 'Saved revision ' + item.revision}
          {item.changes > 0 && ' · ' + item.changes + ' changed'} </span>
        {item.verdict && item.verdict !== 'unanswered' && <span>{item.verdict === 'unknown' ? 'Execution details unavailable' : item.verdict.replaceAll('_', ' ')}</span>}
      </li>)}</ul>
      {notes.map(note => <p key={note.kind + note.created_at} className="notice">
        <strong>{note.kind === 'context' ? 'Your context' : 'Your dispute'} · {dateLabel(note.created_at)}</strong>{note.body}
      </p>)}
      <form onSubmit={submit}>
        <label>Feedback type<select name="kind"><option value="context">Add context</option><option value="dispute">Dispute finding</option></select></label>
        <label>Describe what happened<textarea name="body" maxLength={1000} required /></label>
        <button className="btn" disabled={busy}>{busy ? 'Saving…' : 'Save feedback'}</button>
        <p role="status">{status}</p>
      </form>
    </div>
  </details>
}
