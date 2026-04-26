# 05 — Frontend Foundation

---

## `postcss.config.js` — NEW (was missing, breaks Tailwind)

```js
export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
}
```

---

## `vite.config.js` — deployment-aware

```js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: process.env.VITE_API_URL || 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
  },
})
```

---

## `src/services/api.js` — deployment-aware base URL

```js
import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '/api',
  headers: { 'Content-Type': 'application/json' },
})

export const createSession = (hypotheses) =>
  api.post('/sessions', { hypotheses }).then(r => r.data)

export const triggerPipeline = (sessionId) =>
  api.post('/pipeline/run', { session_id: sessionId }).then(r => r.data)

export const getSession = (sessionId) =>
  api.get(`/sessions/${sessionId}`).then(r => r.data)

export const getResults = (sessionId) =>
  api.get(`/pipeline/${sessionId}/results`).then(r => r.data)

export const submitFeedback = (data) =>
  api.post('/feedback', data).then(r => r.data)

export const getRecommendation = (sessionId, nExperiments, budgetLimit) =>
  api.post('/recommendations', {
    session_id: sessionId, n_experiments: nExperiments, budget_limit: budgetLimit,
  }).then(r => r.data)
```

In production behind nginx, base URL stays `/api` (nginx proxies to backend). For split deploys (frontend on Vercel, backend elsewhere), set `VITE_API_BASE=https://api.yourdomain.com/api` at build time.

---

## `src/store/usePipelineStore.js` — progressive state

```js
import { create } from 'zustand'

const usePipelineStore = create((set) => ({
  sessionId: null,
  sessionStatus: null,
  mode: null,

  hypothesisStatuses: {},   // { hypothesisId: statusString }
  qcResults: {},            // { hypothesisId: qcResultObject } — populated from SSE
  planResults: {},          // { hypothesisId: planObject } — populated from SSE
  qualityWarnings: {},      // { hypothesisId: { quality, issues } } — from parser

  results: [],              // full results from GET /results (after completion)
  nExperiments: 3,
  budgetLimit: null,
  recommendation: null,

  isSubmitting: false,
  isLoadingResults: false,

  // Actions
  setSession: (sessionId, mode) =>
    set({ sessionId, mode, sessionStatus: 'running',
          hypothesisStatuses: {}, qcResults: {}, planResults: {}, qualityWarnings: {},
          results: [], recommendation: null }),

  updateHypothesisStatus: (hypothesisId, status) =>
    set(s => ({ hypothesisStatuses: { ...s.hypothesisStatuses, [hypothesisId]: status } })),

  setQCResult: (hypothesisId, qcResult) =>
    set(s => ({ qcResults: { ...s.qcResults, [hypothesisId]: qcResult } })),

  setPlanResult: (hypothesisId, plan) =>
    set(s => ({ planResults: { ...s.planResults, [hypothesisId]: plan } })),

  setQualityWarning: (hypothesisId, data) =>
    set(s => ({ qualityWarnings: { ...s.qualityWarnings, [hypothesisId]: data } })),

  setSessionStatus: (status) => set({ sessionStatus: status }),
  setResults: (results) => set({ results, isLoadingResults: false }),
  setRecommendation: (rec) => set({ recommendation: rec }),
  setNExperiments: (n) => set({ nExperiments: n }),
  setBudgetLimit: (b) => set({ budgetLimit: b }),
  setIsSubmitting: (v) => set({ isSubmitting: v }),
  setIsLoadingResults: (v) => set({ isLoadingResults: v }),

  reset: () => set({
    sessionId: null, sessionStatus: null, mode: null,
    hypothesisStatuses: {}, qcResults: {}, planResults: {}, qualityWarnings: {},
    results: [], recommendation: null, isSubmitting: false, isLoadingResults: false,
  }),
}))

export default usePipelineStore
```

---

## `src/hooks/useSSE.js` — auto-reconnect

```js
import { useEffect, useRef } from 'react'

export function useSSE(sessionId, onMessage) {
  const esRef = useRef(null)

  useEffect(() => {
    if (!sessionId) return

    const baseUrl = import.meta.env.VITE_API_BASE || '/api'
    const es = new EventSource(`${baseUrl}/pipeline/${sessionId}/stream`)
    esRef.current = es

    es.onmessage = (event) => {
      try {
        onMessage(JSON.parse(event.data))
      } catch { /* ignore malformed */ }
    }

    // Do NOT close on error — EventSource auto-reconnects with backoff.
    // Only close on unmount or sessionId change.
    es.onerror = () => {
      // Browser handles reconnect automatically.
      // If we want to give up after N failures, track retries here.
    }

    return () => es.close()
  }, [sessionId])
}
```

---

## `src/hooks/usePipeline.js` — processes SSE data

```js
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
    results: store.results,
    isSubmitting: store.isSubmitting,
    isLoadingResults: store.isLoadingResults,
    reset: store.reset,
  }
}
```

---

## All other frontend foundation files (App.jsx, Header.jsx, main.jsx, formatters.js)

Unchanged from v1. Refer to v1 spec.

---

## Do Not

- Do not close EventSource on `onerror` — the browser auto-reconnects. Only close on unmount.
- Do not omit `postcss.config.js` — without it, Tailwind directives in `index.css` are not processed.
- Do not hardcode `localhost:8000` in the API client — use env vars so it works in deployment.
- Do not put QC/plan data only in `results[]` — populate `qcResults` and `planResults` from SSE for progressive display before the full pipeline completes.
