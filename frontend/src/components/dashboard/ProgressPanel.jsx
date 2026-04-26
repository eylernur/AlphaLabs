import { statusLabel, statusColor } from '../../utils/formatters'

const STAGES = ['parsing', 'qc_running', 'qc_done', 'planning', 'plan_done', 'scoring', 'complete']

function StageBar({ status }) {
  const idx = STAGES.indexOf(status)
  const total = STAGES.length - 1
  const pct = idx === -1 ? 0 : Math.round((idx / total) * 100)

  return (
    <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
      <div
        className={`h-full rounded-full transition-all duration-500 ${
          status === 'complete' ? 'bg-green-500' :
          status === 'failed' ? 'bg-red-400' : 'bg-blue-500'
        }`}
        style={{ width: `${status === 'failed' ? 100 : pct}%` }}
      />
    </div>
  )
}

export default function ProgressPanel({ hypothesisStatuses, results }) {
  const entries = Object.entries(hypothesisStatuses)

  if (entries.length === 0) {
    return (
      <div className="text-sm text-gray-400 animate-pulse">Starting pipeline…</div>
    )
  }

  return (
    <div className="rounded-xl border border-gray-200 bg-white divide-y divide-gray-100">
      <div className="px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wide">
        Pipeline progress
      </div>
      {entries.map(([hypothesisId, status]) => {
        // Find matching raw text from results if available
        const resultEntry = results.find(r => r.hypothesis_id === hypothesisId)
        const label = resultEntry?.raw_text
          ? resultEntry.raw_text.slice(0, 80) + (resultEntry.raw_text.length > 80 ? '…' : '')
          : hypothesisId.slice(0, 8) + '…'

        return (
          <div key={hypothesisId} className="px-5 py-3 space-y-2">
            <div className="flex items-center justify-between gap-4">
              <p className="text-sm text-gray-700 truncate flex-1">{label}</p>
              <span className={`text-xs font-medium whitespace-nowrap ${statusColor(status)}`}>
                {statusLabel(status)}
              </span>
            </div>
            <StageBar status={status} />
          </div>
        )
      })}
    </div>
  )
}
