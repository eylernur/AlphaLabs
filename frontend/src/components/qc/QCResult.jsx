import NoveltyBadge from './NoveltyBadge'

function EvidenceBar({ score }) {
  const pct = Math.round((score ?? 0) * 100)
  const color = pct >= 70 ? 'bg-amber-400' : pct >= 30 ? 'bg-blue-400' : 'bg-green-400'
  return (
    <div className="flex items-center gap-3">
      <div className="flex-1 h-1.5 rounded-full bg-gray-100 overflow-hidden">
        <div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs tabular-nums text-gray-500 w-8 text-right">{pct}%</span>
    </div>
  )
}

export default function QCResult({ qcResult }) {
  if (!qcResult) return null

  const { novelty_signal, references, evidence_score, cited_gaps } = qcResult

  return (
    <div className="rounded-xl border border-gray-200 bg-white p-5 space-y-4">
      {/* Novelty + evidence score row */}
      <div className="flex flex-wrap items-center gap-3">
        <NoveltyBadge noveltySignal={novelty_signal} />
        <div className="flex-1 min-w-[140px]">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs text-gray-400">Prior evidence</span>
          </div>
          <EvidenceBar score={evidence_score} />
        </div>
      </div>

      {/* Cited gaps */}
      {cited_gaps && (
        <div>
          <h4 className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-1">Novel aspect</h4>
          <p className="text-sm text-gray-700 leading-relaxed">{cited_gaps}</p>
        </div>
      )}

      {/* References */}
      {references?.length > 0 && (
        <div>
          <h4 className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">
            Related literature ({references.length})
          </h4>
          <ul className="space-y-2">
            {references.map((ref, i) => (
              <li key={i} className="text-sm">
                <a
                  href={ref.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-medium text-gray-900 hover:text-blue-600 transition-colors"
                >
                  {ref.title}
                </a>
                {ref.relevance && (
                  <p className="text-gray-500 text-xs mt-0.5">{ref.relevance}</p>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
