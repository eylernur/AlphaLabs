import { useCallback } from 'react'
import usePipelineStore from '../store/usePipelineStore'
import { createSession, triggerPipeline, getResults } from '../services/api'
import { useSSE } from './useSSE'

export function usePipeline() {
  const store = usePipelineStore()

  const submit = useCallback(async (hypotheses) => {
    store.setIsSubmitting(true)
    try {
      const { session_id, mode } = await createSession(hypotheses)
      store.setSession(session_id, mode)
      // Pipeline starts after session is set — SSE manager buffers events
      // so even if subscription is slightly late, no events are lost.
      await triggerPipeline(session_id)
    } finally {
      store.setIsSubmitting(false)
    }
  }, [])

  useSSE(store.sessionId, async (event) => {
    if (event.type === 'heartbeat') return

    if (event.type === 'progress') {
      if (event.hypothesis_id) {
        store.updateHypothesisStatus(event.hypothesis_id, event.status)
      }

      // Progressive data from SSE events
      if (event.status === 'parsed' && event.data) {
        store.setQualityWarning(event.hypothesis_id, event.data)
      }
      if (event.status === 'qc_done' && event.data) {
        store.setQCResult(event.hypothesis_id, event.data)
      }
      if (event.status === 'plan_done' && event.data) {
        if (event.data.learning_trace) {
          store.setLearningTrace(event.hypothesis_id, event.data.learning_trace)
        }
        store.setPlanResult(event.hypothesis_id, event.data)
      }

      if (event.status === 'complete' && !event.hypothesis_id) {
        store.setSessionStatus('complete')
      }
      if (event.status === 'failed' && !event.hypothesis_id) {
        store.setSessionStatus('failed')
      }
    }

    if (event.type === 'session_complete') {
      store.setIsLoadingResults(true)
      try {
        const data = await getResults(store.sessionId)
        store.setResults(data.results || [])
        store.setSessionStatus(data.session_status)
      } finally {
        store.setIsLoadingResults(false)
      }
    }
  })

  return {
    submit,
    sessionId: store.sessionId,
    sessionStatus: store.sessionStatus,
    mode: store.mode,
    hypothesisStatuses: store.hypothesisStatuses,
    qcResults: store.qcResults,
    planResults: store.planResults,
    qualityWarnings: store.qualityWarnings,
    learningTraces: store.learningTraces,
    results: store.results,
    isSubmitting: store.isSubmitting,
    isLoadingResults: store.isLoadingResults,
    reset: store.reset,
  }
}
