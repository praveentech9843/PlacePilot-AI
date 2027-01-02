import { request } from './api'
import type { Priority } from './preparationApi'

export type Proposal = {
  id: string; skill: string; activity: string; minutes: number; plan_revision: number
  status: 'pending' | 'accepted' | 'dismissed'
}
export type Exchange = {
  revision: number; question: string; explanation: string; example: string; limitations: string
  actions: string[]; suggestion: Proposal | null; created_at: string
  evidence: { finding_id: string; skill: string; reason: string; practice: Record<string, number> }[]
}
export type MentorView = {
  provider: 'missing_key' | 'configured' | 'unsupported_model' | 'review_required'
  model: string; notice: string; consent: boolean; consent_revision: number; active: boolean
  attempt_id: string | null; result_version: number | null; goal: string | null
  revision: number; plan_revision: number | null; skills: Priority[]; messages: Exchange[]; more: boolean
}
export type Question = { finding_id: string; question: string; style: string; minutes: number }

export function mentor(csrf: string) {
  const root = '/mentor'
  return {
    read: (id?: string, before?: number) => {
      const params = new URLSearchParams()
      if (id) params.set('attempt_id', id)
      if (before) params.set('before', String(before))
      return request<MentorView>(root + (params.size ? '?' + params : ''))
    },
    consent: (view: MentorView, granted: boolean) => request(root + '/consent', 'PUT', {
      granted, model: view.model, notice: view.notice, revision: view.consent_revision,
    }, csrf),
    send: (view: MentorView, data: Question) => request<Exchange>(root + '/' + view.attempt_id + '/messages', 'POST', {
      ...data, result_version: view.result_version, revision: view.revision, consent_revision: view.consent_revision,
    }, csrf, 35000),
    decide: (view: MentorView, proposal: Proposal, accept: boolean) =>
      request(root + '/' + view.attempt_id + '/suggestions/' + proposal.id, 'PUT',
        accept ? { decision: 'accepted', minutes: proposal.minutes, activity: proposal.activity }
          : { decision: 'dismissed' }, csrf),
  }
}
