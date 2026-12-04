import type { Lift, SessionStatus } from './common'

export interface HistorySession {
  id: string
  date: string
  lift: Lift
  topSet: string
  rpe: string
  phase: string
  status: SessionStatus
}
