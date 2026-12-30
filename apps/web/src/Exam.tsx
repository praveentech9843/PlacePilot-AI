import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, Check, Clock3, Flag, Maximize, RotateCcw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ApiError } from './api'
import { Brand } from './Dashboard'
import { sectionNames, type AttemptApi, type Item, type Observation, type Section, type Snapshot, type Student } from './assessmentApi'

const PythonEditor = lazy(() => import('./PythonEditor'))
const answered = (item: Item) => item.option !== null || Boolean(item.code?.trim())

export function enterFullscreen() {
  if (document.fullscreenEnabled && !document.fullscreenElement) {
    void document.documentElement.requestFullscreen().catch(() => undefined)
  }
}

function CodingPrompt({ text }: { text: string }) {
  return text.split(/\n(?=(?:Input|Output|Constraints|Sample input|Sample output)\b)/i).map((part, index) => {
    const heading = part.match(/^(Sample input|Sample output|Input|Output|Constraints)\b/i)
    if (!heading) return <p key={index}>{part}</p>
    const body = part.slice(heading[0].length).replace(/^[: ]+/, '').trimStart()
    return <div key={index}><h3>{heading[0]}</h3>
      {/^sample/i.test(part) ? <pre>{body}</pre> : <p>{body}</p>}
    </div>
  })
}

type Props = {
  snapshot: Snapshot; section: Section; api: AttemptApi
  update: (data: Snapshot) => void; onError: Student['onError']
}

function useObservations(api: AttemptApi, onError: Student['onError']) {
  const [warning, setWarning] = useState('')
  const [offline, setOffline] = useState(!navigator.onLine)
  const [fullscreen, setFullscreen] = useState(!!document.fullscreenElement)
  useEffect(() => {
    const pending: Observation[] = []
    let sending = false
    let live = true
    async function flush() {
      if (sending || !navigator.onLine) return
      sending = true
      try {
        while (live && pending.length) {
          await api.observe(pending[0])
          pending.shift()
        }
      } catch (error) {
        if (live && error instanceof ApiError && error.status === 401) onError(error)
        else if (live && error instanceof ApiError && error.status === 409) setWarning(error.message)
      } finally { sending = false }
    }
    function observe(event: Omit<Observation, 'event_id'>) {
      pending.push({ event_id: crypto.randomUUID(), ...event })
      void flush()
    }
    function screenChanged() {
      setFullscreen(!!document.fullscreenElement)
      if (!document.fullscreenElement) {
        setWarning('You left fullscreen. The clock continues. Return to fullscreen when ready.')
        observe({ kind: 'fullscreen_exit' })
      }
    }
    function visibility() {
      observe({ kind: 'visibility_change', visibility: document.hidden ? 'hidden' : 'visible' })
      if (document.hidden) setWarning('Tab visibility changed. The clock continues and no penalty was applied.')
    }
    function disconnected() {
      setOffline(true)
      observe({ kind: 'connection_interruption' })
    }
    function connected() { setOffline(false); void flush() }
    document.addEventListener('fullscreenchange', screenChanged)
    document.addEventListener('visibilitychange', visibility)
    window.addEventListener('offline', disconnected)
    window.addEventListener('online', connected)
    const retry = window.setInterval(flush, 5000)
    return () => {
      live = false
      window.clearInterval(retry)
      document.removeEventListener('fullscreenchange', screenChanged)
      document.removeEventListener('visibilitychange', visibility)
      window.removeEventListener('offline', disconnected)
      window.removeEventListener('online', connected)
    }
  }, [api, onError])
  return { warning, setWarning, offline, fullscreen }
}

export function Exam({ snapshot, section, api, update, onError }: Props) {
  const [items, setItems] = useState(section.items)
  const [cursor, setCursor] = useState(section.cursor - 1)
  const [dirty, setDirty] = useState(false)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const [blocked, setBlocked] = useState(false)
  const [seconds, setSeconds] = useState(remaining)
  const revision = useRef(snapshot.revision)
  const draft = useRef<Item | null>(null)
  const saving = useRef<Promise<void> | null>(null)
  const locked = useRef(false)
  const dialog = useRef<HTMLDialogElement>(null)
  const { warning, setWarning, offline, fullscreen } = useObservations(api, onError)
  const item = items[cursor]
  const coding = item.format === 'coding'
  const last = section.ordinal === Object.keys(sectionNames).length
  const count = items.filter(answered).length
  const [anchor] = useState(() => performance.now())
  function remaining() {
    return Math.max(0, Math.ceil((Date.parse(section.deadline) - Date.parse(snapshot.server_time)) / 1000))
  }

  const handle = useCallback((error: unknown) => {
    if (error instanceof ApiError && error.status === 401) return onError(error)
    if (error instanceof ApiError && [403, 404, 409].includes(error.status)) {
      setBlocked(true)
      dialog.current?.close()
    }
    setProblem(error instanceof Error ? error.message : 'The request failed. Check your connection.')
  }, [onError])

  useEffect(() => {
    let live = true
    let end = anchor + Date.parse(section.deadline) - Date.parse(snapshot.server_time)
    let checking = false
    async function sync() {
      if (checking || locked.current || !navigator.onLine) return
      checking = true
      const sent = performance.now()
      const before = revision.current
      try {
        const current = await api.read()
        if (!live) return
        if (!current.section || current.section.ordinal !== section.ordinal) {
          update(current)
          return
        }
        end = (sent + performance.now()) / 2 + Date.parse(current.section.deadline) - Date.parse(current.server_time)
        if (!saving.current && !locked.current && revision.current === before && current.revision > before) {
          handle(new ApiError(409, 'stale_attempt'))
        }
      } catch (error) { if (live) handle(error) }
      finally { checking = false }
    }
    function tick() {
      const left = Math.max(0, Math.ceil((end - performance.now()) / 1000))
      setSeconds(left)
      if (left) return
      dialog.current?.close()
      void sync()
    }
    function visible() { if (!document.hidden) void sync() }
    const timer = window.setInterval(tick, 1000)
    const verify = window.setInterval(visible, 60000)
    document.addEventListener('visibilitychange', visible)
    window.addEventListener('online', visible)
    return () => {
      live = false
      window.clearInterval(timer)
      window.clearInterval(verify)
      document.removeEventListener('visibilitychange', visible)
      window.removeEventListener('online', visible)
    }
  }, [api, update, section, snapshot.server_time, anchor, handle])

  const flush = useCallback(() => {
    if (saving.current) return saving.current
    async function send() {
      while (draft.current) {
        const change = draft.current
        const { code, option, flagged } = change
        if (new TextEncoder().encode(code ?? '').length > 65536 || code?.includes('\0')) {
          throw new Error('Remove null characters and keep your code within 65,536 UTF-8 bytes.')
        }
        const ack = await api.save(change.id, revision.current, { code, option, flagged })
        revision.current = ack.revision
        if (draft.current === change) draft.current = null
      }
      setDirty(false)
      setProblem('')
    }
    saving.current = send().finally(() => { saving.current = null })
    return saving.current
  }, [api])

  const expired = seconds === 0
  useEffect(() => {
    if (!dirty || offline || blocked || busy || expired) return
    const timer = window.setTimeout(() => void flush().catch(handle), coding ? 400 : 0)
    return () => window.clearTimeout(timer)
  }, [item, dirty, offline, blocked, busy, coding, flush, handle, expired])

  useEffect(() => {
    function unload(event: BeforeUnloadEvent) {
      if (draft.current) event.preventDefault()
    }
    window.addEventListener('beforeunload', unload)
    return () => window.removeEventListener('beforeunload', unload)
  }, [])

  function edit(fields: Partial<Item>) {
    if (locked.current || blocked || !seconds) return
    const changed = { ...item, ...fields }
    draft.current = changed
    setDirty(true)
    setItems(items.map(entry => entry.id === changed.id ? changed : entry))
  }

  async function act(action: 'review' | 'finish' | number) {
    if (locked.current || blocked || !seconds || offline) return
    locked.current = true
    setBusy(true)
    try {
      await flush()
      if (typeof action === 'number') {
        const ack = await api.go(items[action].id, revision.current)
        revision.current = ack.revision
        setCursor(action)
        document.getElementById('question')?.focus()
      } else if (action === 'review') dialog.current?.showModal()
      else {
        if (last) {
          const receipt = await api.submit(revision.current)
          update({ ...snapshot, receipt, section: null, state: 'submitted' })
        } else update(await api.complete(section.ordinal, revision.current))
      }
    } catch (error) {
      dialog.current?.close()
      handle(error)
    } finally {
      locked.current = false
      setBusy(false)
    }
  }

  const unavailable = busy || blocked || !seconds
  const palette = <div className="palette">{items.map((q, index) => {
    const state = dirty && index === cursor ? 'Unsaved' : answered(q) ? 'Answered' : 'Unanswered'
    return <button key={q.id} className={state.toLowerCase()} aria-current={index === cursor ? 'step' : undefined}
      aria-label={'Question ' + q.position + ', ' + state + (q.flagged ? ', flagged' : '')}
      disabled={unavailable || offline} onClick={() => void act(index)}>
      {q.position}{q.flagged && <Flag size={13} fill="currentColor" />}</button>
  })}</div>
  return <main className="assessment exam">
    <header className="exam-head"><Brand />
      <span className="exam-target">{snapshot.goal} · Strict drive</span>
      <div className="action-row">
        {!fullscreen && document.fullscreenEnabled && <button className="line-action" onClick={enterFullscreen}><Maximize />Fullscreen</button>}
        <div className="clock" role="timer" aria-label="Section time remaining"><Clock3 />
          {String(Math.floor(seconds / 60)).padStart(2,'0')}:{String(seconds % 60).padStart(2,'0')}
        </div>
      </div>
    </header>
    {warning && <div className="notice" role="status">{warning} <button onClick={() => setWarning('')}>Dismiss</button></div>}
    {offline && <div className="notice" role="alert">Connection lost. Keep this page open. Unsaved work will retry on reconnect while time remains.</div>}
    {problem && <div className="notice" role="alert">{problem} {blocked || !dirty ?
      <><button onClick={() => window.location.reload()}>Reload saved state</button> · <Link to="/assessment">My drive</Link></> :
      <button onClick={() => void flush().catch(handle)}>Retry save</button>}</div>}
    {!seconds && <div className="notice" role="status">Time is up. Checking the server for your next step…</div>}
    <div className="section-heading">
      <div><p className="eyebrow">Section {section.ordinal} of 5</p><h1>{sectionNames[section.code]}</h1></div>
      <div className="section-count">{count} of {items.length} answered
        <progress aria-label="Section answers" value={count} max={items.length} /></div>
    </div>
    <div className={'work-grid' + (coding ? ' coding' : '')}>
      <section className="paper question-panel">
        <div className="exam-row"><h2 id="question" tabIndex={-1}>{coding ? 'Problem' : 'Question'} {item.position}</h2>
          <span role="status" className="save-state">{dirty ? (offline || problem ? 'Unsaved' : 'Saving…') : <><Check /> Saved</>}</span></div>
        <div className="prompt">{coding ? <CodingPrompt text={item.prompt} /> : item.prompt}</div>
        {!coding && <fieldset className="answers" disabled={unavailable}>
          <legend className="sr-only">Select an answer</legend>
          {item.options.map((option, index) => <label key={index}>
            <input type="radio" name="option" checked={item.option === index + 1} onChange={() => edit({ option: index + 1 })} />
            <span>{option}</span>
          </label>)}
        </fieldset>}
        <div className="action-row">
          <button className="line-action" aria-pressed={item.flagged} disabled={unavailable}
            onClick={() => edit({ flagged: !item.flagged })}><Flag />{item.flagged ? 'Marked for review' : 'Mark for review'}</button>
          <button className="line-action" disabled={unavailable || !answered(item)}
            onClick={() => edit({ option: null, code: null })}><RotateCcw />Clear response</button>
        </div>
      </section>
      {coding && <section className="paper editor-panel"><h2>Python 3</h2>
        <div inert={unavailable}><Suspense fallback={<p>Loading editor…</p>}>
          <PythonEditor key={item.id} value={item.code ?? ''} onChange={code => edit({ code: code || null })} />
        </Suspense></div>
        <p className="subtle">Sample execution is unavailable. The worker grades saved code after submission.</p>
      </section>}
      <aside className="paper navigator"><h2>Questions</h2>{palette}
        <div className="legend"><span>Answered</span><span>Unanswered</span><span>Unsaved</span><span><Flag size={15} />Flagged</span></div>
        <button className="btn" disabled={unavailable || offline} onClick={() => void act('review')}>Review section <ArrowRight /></button>
      </aside>
      <div className="exam-row steps">
        <button className="line-action" disabled={unavailable || offline || cursor === 0} onClick={() => void act(cursor - 1)}><ArrowLeft />Previous</button>
        {cursor + 1 < items.length ? <button className="btn" disabled={unavailable || offline} onClick={() => void act(cursor + 1)}>Next <ArrowRight /></button>
          : <button className="btn" disabled={unavailable || offline} onClick={() => void act('review')}>Review section</button>}
      </div>
    </div>
    <dialog ref={dialog} className="paper review" aria-labelledby="review-heading">
      <h2 id="review-heading">{last ? 'Submit assessment?' : 'Finish this section?'}</h2>
      <p>{count} answered · {items.length - count} unanswered · {items.filter(q => q.flagged).length} flagged</p>
      <p>{last ? 'Your saved responses will be final and sent for grading.' : 'This locks the section and starts the next timer immediately. Unused time is lost.'}</p>
      <div className="action-row"><button className="line-action" disabled={busy} onClick={() => dialog.current?.close()}>Go back</button>
        <button className="btn" disabled={unavailable || offline} onClick={() => void act('finish')}>{last ? 'Submit assessment' : 'Complete section'}</button></div>
    </dialog>
  </main>
}
