const AXES = [
  { key: 'novelty_score', label: 'Novelty', color: 'bg-violet-500' },
  { key: 'evidence_score', label: 'Evidence', color: 'bg-blue-500' },
  { key: 'cost_score', label: 'Cost efficiency', color: 'bg-green-500' },
  { key: 'risk_score', label: 'Low risk', color: 'bg-amber-500' },
]

export default function ScoreCard({ score }) {
  if (!score) return null

  return (
    <div className="space-y-2">
      {AXES.map(({ key, label, color }) => {
        const val = score[key] ?? 0
        const pct = Math.round((val / 10) * 100)
        return (
          <div key={key} className="flex items-center gap-2 text-xs">
            <span className="w-24 shrink-0 text-gray-500">{label}</span>
            <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
              <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
            </div>
            <span className="w-6 text-right font-medium text-gray-700">{val.toFixed(1)}</span>
          </div>
        )
      })}
    </div>
  )
}
