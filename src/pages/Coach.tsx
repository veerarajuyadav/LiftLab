import { useEffect, useState } from 'react'
import { Badge } from '../components/Badge'
import { SectionCard } from '../components/SectionCard'
import {
  getAthlete,
  getCoachConversation,
  getCoachConversations,
  getRecoverySummary,
  sendCoachMessage,
  type ApiCoachMessage,
  type ApiRecoverySummary,
} from '../lib/api'

export function Coach() {
  const [athleteId, setAthleteId] = useState<number | null>(null)
  const [conversationId, setConversationId] = useState<number | undefined>()
  const [messages, setMessages] = useState<ApiCoachMessage[]>([])
  const [summary, setSummary] = useState<ApiRecoverySummary | null>(null)
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showTrace, setShowTrace] = useState(false)
  const [latestResult, setLatestResult] = useState<Awaited<ReturnType<typeof sendCoachMessage>> | null>(null)

  useEffect(() => {
    getAthlete()
      .then(async (athlete) => {
        setAthleteId(athlete.id)
        const [conversations, recovery] = await Promise.all([
          getCoachConversations(athlete.id),
          getRecoverySummary(athlete.id),
        ])
        setSummary(recovery)
        const latest = conversations[0]
        if (latest) {
          setConversationId(latest.id)
          const conversation = await getCoachConversation(athlete.id, latest.id)
          setMessages(conversation.messages)
        }
      })
      .catch((requestError: unknown) => {
        setError(requestError instanceof Error ? requestError.message : 'Unable to load coach context.')
      })
  }, [])

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!input.trim() || athleteId == null) return
    const content = input.trim()
    setInput('')
    setLoading(true)
    setError(null)
    try {
      const result = await sendCoachMessage(athleteId, content, conversationId)
      setConversationId(result.conversation_id)
      setLatestResult(result)
      const conversation = await getCoachConversation(athleteId, result.conversation_id)
      setMessages(conversation.messages)
    } catch (requestError: unknown) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to contact LiftLab Coach.')
    } finally {
      setLoading(false)
    }
  }

  const structured = latestResult?.response
  const semanticStatus = latestResult?.semantic_validation?.status
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold text-text">LiftLab Coach</h2>
        <p className="mt-1 text-sm text-text-muted">Evidence-aware coaching proposals. No program changes are applied automatically.</p>
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_280px]">
        <SectionCard title="Conversation" subtitle="AI Coach v1">
          <div className="min-h-64 space-y-3">
            {messages.length === 0 && (
              <p className="rounded-lg border border-border bg-surface-2/40 p-4 text-sm text-text-muted">
                Ask about today’s training, progress, recovery, or a technique finding.
              </p>
            )}
            {messages.map((message) => (
              <div key={message.id} className={`rounded-lg p-3 text-sm ${message.role === 'user' ? 'ml-8 bg-accent-soft text-text' : 'mr-8 border border-border bg-surface-2/40 text-text-muted'}`}>
                <p className="mb-1 text-xs font-semibold uppercase text-text-faint">{message.role === 'user' ? 'You' : 'LiftLab Coach'}</p>
                <p>{message.content}</p>
              </div>
            ))}
            {structured && (
              <div className="space-y-3 rounded-lg border border-accent/30 bg-accent-soft/30 p-4 text-sm text-text-muted">
                {semanticStatus && (
                  <p className="flex items-center gap-2 text-xs font-semibold uppercase text-text-faint">
                    Semantic safety
                    <Badge variant={semanticStatus === 'ACCEPTED' ? 'success' : semanticStatus === 'MODIFIED' ? 'warning' : 'danger'}>
                      {semanticStatus}
                    </Badge>
                  </p>
                )}
                <div>
                  <p className="font-semibold text-text">Coach’s take</p>
                  <p className="mt-1">{structured.summary}</p>
                </div>
                <div><p className="font-semibold text-text">What I see</p><p className="mt-1">{structured.current_situation}</p></div>
                <div><p className="font-semibold text-text">Why I think this</p><p className="mt-1">{structured.why}</p></div>
                {structured.recommendation && (
                  <div>
                    <p className="font-semibold text-text">Proposed action <Badge variant="warning">PROPOSED</Badge></p>
                    <p className="mt-1">{structured.recommendation.action}</p>
                    {structured.recommendation.exercise && <p className="mt-1">{structured.recommendation.exercise} · {structured.recommendation.load ?? 'Load not specified'} × {structured.recommendation.sets ?? '—'} × {structured.recommendation.reps ?? '—'}</p>}
                  </div>
                )}
                <div><p className="font-semibold text-text">Reassessment</p><p className="mt-1">{structured.reassessment}</p></div>
                {structured.missing_information.length > 0 && <div><p className="font-semibold text-text">What I still need to know</p><ul className="mt-1 list-disc pl-5">{structured.missing_information.map((item) => <li key={item}>{item}</li>)}</ul></div>}
                <p className="text-xs text-text-faint">Confidence: {structured.confidence}. {structured.limitations.join(' ')}</p>
              </div>
            )}
          </div>
          <form onSubmit={submit} className="mt-4 flex gap-2">
            <input value={input} onChange={(event) => setInput(event.target.value)} placeholder="Ask LiftLab Coach…" className="min-w-0 flex-1 rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm text-text" />
            <button type="submit" disabled={loading || athleteId == null} className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-50">{loading ? 'Thinking…' : 'Ask'}</button>
          </form>
          {error && <p className="mt-2 text-xs text-danger">{error}</p>}
          {latestResult?.tool_trace && (
            <button type="button" onClick={() => setShowTrace((value) => !value)} className="mt-3 text-xs text-accent-strong">
              {showTrace ? 'Hide developer trace' : 'Show developer trace'}
            </button>
          )}
          {showTrace && (
            <pre className="mt-2 max-h-48 overflow-auto rounded bg-surface-2 p-3 text-xs text-text-faint">
              {JSON.stringify(
                {
                  trace_summary: latestResult?.trace_summary,
                  tool_trace: latestResult?.tool_trace,
                },
                null,
                2,
              )}
            </pre>
          )}
        </SectionCard>

        <SectionCard title="Current context" subtitle="Read-only indicators">
          <div className="space-y-3 text-sm">
            <div className="flex justify-between"><span className="text-text-muted">Recovery</span><span className="font-medium text-text">{summary?.status ?? '—'}</span></div>
            <div className="flex justify-between"><span className="text-text-muted">Sleep average</span><span className="font-medium text-text">{summary?.sleep.average_hours ?? '—'} h</span></div>
            <div className="flex justify-between"><span className="text-text-muted">Readiness</span><span className="font-medium text-text">{summary?.readiness.average ?? '—'}</span></div>
            <p className="border-t border-border pt-3 text-xs text-text-faint">Missing context is reported as unavailable rather than filled with assumptions.</p>
          </div>
        </SectionCard>
      </div>
    </div>
  )
}
