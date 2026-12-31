import { request, type Identity, type Profile } from './api'

export type Student = { user: Identity; profile: Profile; onError: (error: unknown) => void }
export type Entry = {
  id: string; campaign: string; version: number; goal: string; policy: string; revision: number
  started_at: string; skill_focus: string | null
  state: 'active' | 'submitted' | 'evaluating' | 'evaluated' | 'abandoned' | 'interrupted'
}
export type Answer = { option: number | null; code: string | null; flagged: boolean }
export type Item = Answer & {
  id: string; position: number; format: 'mcq' | 'coding'; prompt: string; options: string[]
}
export type Section = {
  ordinal: number; code: string; deadline: string; opened_at: string; cursor: number; items: Item[]
}
export type Ticket = { id: string; submitted_at: string; reason: string; revision: number }
export type Snapshot = Entry & { server_time: string; section: Section | null; receipt: Ticket | null }
export type History = { attempts: Entry[]; blockers: string[] }
export type Evidence = { correct: number; incorrect: number; unanswered: number; marks: string; maximum: number }
export type Report = {
  version: number; policy: string; marks: string; percentage: string; totals: Evidence
  sections: Record<string, Evidence>; skills: (Evidence & { skill: string; section: string })[]
}
export type Outcome = { status: 'evaluated' | 'pending' | 'unavailable'; result: Report | null }
export type Observation = { event_id: string; kind: 'fullscreen_exit' | 'connection_interruption' | 'visibility_change'; visibility?: 'visible' | 'hidden' }
type Ack = { revision: number; saved_at: string }
type Notes = { skill: string; notes: string }
export type Feedback = { kind: 'context' | 'dispute'; body: string; created_at: string }
export type Finding = {
  id: string; kind: 'practice' | 'strength' | 'isolated' | 'insufficient' | 'coding' | 'completion' | 'changes'
  section: string; skill: string | null; evidence_count: number; interpretation: string
  uncertainty: string; priority: string; expired: boolean | null; feedback: Feedback[]
  items: { position: number; outcome: 'correct' | 'incorrect' | 'unanswered'; revision: number | null
    changes: number; verdict: string | null; marks: string; maximum: number }[]
}
export type Diagnosis = {
  goal: string; started_at: string; marks: string; correct: number; incorrect: number; unanswered: number
  result_version: number; rule: string; developer_pilot: boolean; findings: Finding[]
}

export const sectionNames: Record<string, string> = {
  A3b: 'Numerical ability', A3c: 'Verbal ability', A3d: 'Reasoning ability',
  A3f: 'Advanced quantitative & reasoning', A3g: 'Advanced coding',
}
export const dateLabel = (date: string) => new Date(date).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })
export const history = () => request<History>('/attempts')
export const start = (csrf: string) => request<Snapshot>('/attempts', 'POST', undefined, csrf)

export function attemptApi(id: string, csrf: string) {
  const base = '/attempts/' + encodeURIComponent(id)
  return {
    resume: () => request<Snapshot>(base + '/resume', 'POST', undefined, csrf),
    read: () => request<Snapshot>(base),
    save: (key: string, revision: number, answer: Answer) =>
      request<Ack>(base + '/responses/' + key, 'PUT', { ...answer, revision }, csrf),
    go: (key: string, revision: number) =>
      request<Ack>(base + '/cursor/' + key, 'PUT', { revision }, csrf),
    observe: (event: Observation) => request<Ack>(base + '/events', 'POST', event, csrf),
    complete: (ordinal: number, revision: number) =>
      request<Snapshot>(base + '/sections/' + ordinal + '/complete', 'POST', { revision }, csrf),
    submit: (revision: number) => request<Ticket>(base + '/submit', 'POST', { revision }, csrf),
    result: () => request<Outcome>(base + '/result'),
    diagnosis: () => request<Diagnosis>(base + '/diagnosis'),
    feedback: (id: string, note: Pick<Feedback, 'kind' | 'body'>) =>
      request<Feedback>(base + '/diagnosis/' + id + '/feedback', 'POST', note, csrf),
    notes: () => request<Notes | null>(base + '/reflection'),
    reflect: (data: Notes) => request<Notes>(base + '/reflection', 'PUT', data, csrf),
  }
}
export type AttemptApi = ReturnType<typeof attemptApi>
