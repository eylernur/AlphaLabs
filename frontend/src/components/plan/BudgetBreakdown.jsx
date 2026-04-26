export default function BudgetBreakdown({ budget }) {
  if (!budget) return <p className="text-sm text-gray-400">No budget information available.</p>

  return (
    <div className="space-y-5">
      {/* Total */}
      <div className="flex items-baseline gap-3">
        <span className="text-3xl font-bold text-gray-900">{budget.total_estimate ?? '—'}</span>
        {budget.currency && <span className="text-sm text-gray-400">{budget.currency}</span>}
      </div>

      {/* Line items */}
      {budget.line_items?.length > 0 && (
        <div>
          <h4 className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Line items</h4>
          <ul className="divide-y divide-gray-100 rounded-lg border border-gray-100 overflow-hidden">
            {budget.line_items.map((item, i) => (
              <li key={i} className="flex justify-between items-center px-4 py-2.5 text-sm bg-white hover:bg-gray-50">
                <span className="text-gray-700">{item.item}</span>
                <span className="font-medium text-gray-900 tabular-nums">{item.cost}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Assumptions */}
      {budget.assumptions?.length > 0 && (
        <div>
          <h4 className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Assumptions</h4>
          <ul className="space-y-1">
            {budget.assumptions.map((a, i) => (
              <li key={i} className="flex gap-2 text-sm text-gray-600">
                <span className="text-gray-400 flex-shrink-0">•</span>
                <span>{a}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
