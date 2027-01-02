export type ServiceStatus = 'checking' | 'ready' | 'unavailable'

export type Identity = { id: string; full_name: string; email: string; csrf_token: string }
export type Profile = {
  college_name: string
  degree: string
  department: string
  graduation_year: number
  technical_skills: string[]
}

const errors: Record<string, string> = {
  mentor_active: 'Finish the timed drive before asking your mentor.',
  mentor_stale: 'Your study evidence or consent changed. Refresh to continue.',
  mentor_consent: 'Review your consent settings before continuing.',
  mentor_rate: 'Wait a minute before sending another question.',
  mentor_invalid: 'The reply could not be verified. Try a different learning question.',
  mentor_question: 'Ask about a learning concept without personal information, code or exam answers.',
  mentor_unavailable: 'The mentor is unavailable. You can continue your study plan.',
  mentor_missing: 'This suggestion is unavailable for your current result.',
  mentor_context: 'Choose a shorter learning request.',
  finding_missing: 'This finding has changed. Refresh the diagnosis to see the latest version.',
  pilot_registered: 'The pilot owner has registered. Please sign in.',
  target_locked: 'Finish your active assessment before changing your target.',
  target_missing: 'Choose a target and check that your skill focus is still in your profile.',
  profile_missing: 'Complete your profile first.',
  policy_pending: 'The PlacePilot scoring policy awaits independent review.',
  inventory_shortage: 'Two complete, independently reviewed and published forms are required.',
  evaluator_unavailable: 'The evaluator is unavailable.',
  evaluation_unavailable: 'The grading service is unavailable. Check readiness again.',
  runner_unverified: 'The Python runner needs verification.',
  worker_unavailable: 'No grading worker has a current verification.',
  reassessment_unavailable: 'A fresh assessment is not available yet.',
  session_conflict: 'Another session holds this assessment. Sign out there or wait for it to expire, then resume here.',
  stale_attempt: 'The section ended or another save took precedence. Your last change was rejected.',
  attempt_missing: 'This assessment is unavailable for your account.',
  invalid_answer: 'The server rejected this response. Check your answer.',
  drive_unavailable: 'This version is unavailable. Refresh the catalogue to see the latest information.',
  invalid_target: 'Choose a goal listed for this drive.',
  invalid_skill: 'Choose a skill from your profile.',
  already_reported: 'You have already reported this claim.',
  invalid_claim: 'Check the claim and description.',
  invalid_credentials: 'The email or password is incorrect.',
  email_unavailable: 'This email is registered. Sign in to continue.',
  unauthorized: 'Your session expired. Please sign in again.',
  csrf_invalid: 'Your session changed. Refresh the page and try again.',
  origin_rejected: 'Use the configured PlacePilot web address to continue.',
  rate_limited: 'Too many attempts. Try again in a minute.',
  invalid_input: 'Check your entries and try again.',
  database_unavailable: 'The service is unavailable. Please try again shortly.',
  preparation_missing: 'Complete a placement drive to build a plan from your results.',
  diagnosis_unavailable: 'Your preparation plan needs a finalized result.',
  plan_conflict: 'The plan or result changed. Refresh to see the latest version.',
  invalid_plan: 'Choose current priorities and allow at least five minutes per task, up to ten hours in total.',
  task_missing: 'This task belongs to an earlier plan. Refresh to see your current result.',
  task_inactive: 'Resume the task to continue practice.',
  learning_unavailable: 'This exercise is unavailable. Check the current inventory and grading status.',
  practice_missing: 'This practice session is unavailable.',
  practice_closed: 'Your response has already been submitted. Refresh to see its status.',
}

export class ApiError extends Error {
  constructor(readonly status: number, readonly code: string) {
    super(errors[code] ?? 'Unable to connect to PlacePilot. Please try again.')
  }
}

export async function request<T>(path: string, method = 'GET', data?: object, csrf?: string, timeout = 15000): Promise<T> {
  const headers = new Headers()
  if (data) headers.set('Content-Type', 'application/json')
  if (csrf) headers.set('X-CSRF-Token', csrf)
  try {
    const response = await fetch('/api/v1' + path, {
      method, headers, credentials: 'same-origin', cache: 'no-store',
      body: data ? JSON.stringify(data) : undefined,
      signal: AbortSignal.timeout(timeout),
    })
    if (response.status === 204) return undefined as T
    const body = await response.json()
    if (!response.ok) throw new ApiError(response.status, body?.code ?? 'unavailable')
    return body
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError(0, 'network')
  }
}

export const accounts = {
  me: () => request<Identity>('/auth/me'),
  authenticate: (email: string, password: string, fullName?: string) =>
    fullName === undefined
      ? request<Identity>('/auth/login', 'POST', { email, password })
      : request<Identity>('/auth/register', 'POST', { full_name: fullName, email, password }),
  logout: (token: string) => request<void>('/auth/logout', 'POST', undefined, token),
  profile: async () => {
    try {
      return await request<Profile>('/profile')
    } catch (error) {
      if (error instanceof ApiError && error.status === 404 && error.code === 'profile_missing') return null
      throw error
    }
  },
  save: (profile: Profile, token: string) => request<Profile>('/profile', 'PUT', profile, token),
}

export type Claim = { code: string; statement: string; locator: string; minutes: number | null }
export type Drive = {
  campaign: string; version: number; company: string; name: string; title: string
  cohort: string; location: string; publisher: string; url: string; reviewed_on: string
  goals: string[]; claims: Claim[]
  inventory: {
    developer_pilot: boolean; worker_available: boolean
    policy_version: string; policy_reviewed: boolean; evaluator_available: boolean
    runner_verified: boolean; content_reviewed: boolean; assessment_enabled: boolean
    drafted: number; original_drafts: number; per_form: Record<string, number>
    minutes: Record<string, number>; pair_shortage: number
    reviewed: number; published: number; assessment_families: number
    learning_families: number; sections: Record<string, number>
  }
}
export type Choice = { campaign: string; version: number; goal: string; skill_focus: string | null }
export type Issue = { campaign: string; version: number; claim: string; status: 'open' | 'resolved' }
export type Catalogue = {
  drives: Drive[]
  selection: (Choice & { available: boolean }) | null
  issues: Issue[]
}

export const catalogue = {
  read: () => request<Catalogue>('/catalogue'),
  save: (choice: Choice, token: string) => request<Choice>('/target', 'PUT', choice, token),
  report: (data: { campaign: string; version: number; claim: string; description: string }, token: string) =>
    request<Issue>('/source-issues', 'POST', data, token),
}

export async function checkReadiness(signal: AbortSignal): Promise<ServiceStatus> {
  try {
    const response = await fetch('/health/ready', {
      signal: AbortSignal.any([signal, AbortSignal.timeout(6000)]),
      cache: 'no-store',
    })
    if (!response.ok) return 'unavailable'
    const body: unknown = await response.json()
    return body && typeof body === 'object' && 'status' in body && body.status === 'ready'
      ? 'ready'
      : 'unavailable'
  } catch {
    return 'unavailable'
  }
}
