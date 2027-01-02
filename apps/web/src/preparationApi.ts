import { request } from './api'

export type Priority = {
  finding_id: string; skill: string; section: string; reason: string; objective: string
  activity: string; criteria: string; available: number; priority: string
}
export type Practice = {
  id: string; state: 'open' | 'queued' | 'running' | 'graded' | 'unavailable'
  format: 'coding' | 'mcq'; prompt: string | null; options: string[]; choice: number | null
  outcome: string | null; explanation: string | null; exposed_at: string
}
export type Task = Priority & {
  id: string; status: 'accepted' | 'postponed' | 'completed' | 'dismissed'
  minutes: number; practice: Practice[]
}
export type Plan = {
  attempt_id: string; goal: string; pilot: boolean; result_version: number; rule: string
  revision: number | null; budget: number | null; coding_available: boolean
  recommendations: Priority[]; tasks: Task[]
}

const root = '/preparation'
export const preparation = {
  read: (id?: string) => request<Plan>(root + (id ? '?attempt_id=' + encodeURIComponent(id) : '')),
  accept: (id: string, result_version: number, minutes: number, priorities: string[], csrf: string) =>
    request<Plan>(root + '/' + id, 'POST', { result_version, minutes, priorities }, csrf),
  update: (id: string, task: Task, revision: number, csrf: string) =>
    request<Plan>(root + '/' + id + '/tasks/' + task.id, 'PUT',
      { revision, status: task.status, minutes: task.minutes, activity: task.activity }, csrf),
  start: (id: string, taskId: string, csrf: string) =>
    request<Practice>(root + '/' + id + '/tasks/' + taskId + '/practice', 'POST', undefined, csrf),
  submit: (id: string, taskId: string, sessionId: string, response: { choice?: number; code?: string }, csrf: string) =>
    request<Practice>(root + '/' + id + '/tasks/' + taskId + '/practice/' + sessionId, 'POST', response, csrf),
}
