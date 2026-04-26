import { formatCurrency } from '../../utils/formatters'

export default function RecommendationPanel({ recommendation, results }) {
  const { selected_ids, rationale, total_estimated_cost, portfolio_balance } = recommendation

  const selected = results.filter(r => selected_ids.includes(r.hypothesis_id))

  return (
    <div className="rounded-xl border-2 border-green-200 bg-green-50 p-6 space-y-4">
      <div className="flex items-start gap-3">
        <span className="text-2xl">🎯</span>
        <div>
          <h2 className="font-semibold text-gray-900">AI recommendation</h2>
          <p className="text-sm text-gray-600 mt-1 leading-relaxed">{rationale}</p>
        </div>
      </div>

      {/* Selected experiments */}
      <div className="space-y-2">
        {selected.map((r, i) => (
          <div key={r.hypothesis_id} className="flex gap-3 bg-white rounded-lg p-3 border border-green-100">
            <span className="text-green-600 font-bold text-sm w-5 shrink-0">{i + 1}</span>
            <div className="flex-1 min-w-0">
              <p className="text-sm text-gray-800 leading-snug line-clamp-2">{r.raw_text}</p>
              <p className="text-xs text-gray-400 mt-0.5">{r.experiment_type} · {r.plan?.budget?.total_estimate}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="flex gap-6 pt-2 border-t border-green-200 text-sm">
        <div>
          <p className="text-xs text-gray-400">Total estimated cost</p>
          <p className="font-semibold text-gray-900">{total_estimated_cost}</p>
        </div>
        <div className="flex-1">
          <p className="text-xs text-gray-400">Portfolio balance</p>
          <p className="text-gray-700">{portfolio_balance}</p>
        </div>
      </div>
    </div>
  )
}
