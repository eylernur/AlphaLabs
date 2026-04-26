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
