function ListBlock({ title, items, variant = 'neutral' }) {
  if (!items?.length) return null

  const dot = {
    neutral: 'bg-gray-300',
    success: 'bg-green-400',
    danger: 'bg-red-400',
  }[variant]

  return (
    <div>
      <h4 className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">{title}</h4>
      <ul className="space-y-1.5">
        {items.map((item, i) => (
          <li key={i} className="flex gap-2.5 text-sm text-gray-700">
            <span className={`flex-shrink-0 w-1.5 h-1.5 rounded-full mt-1.5 ${dot}`} />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function ValidationSection({ validation }) {
  if (!validation) return <p className="text-sm text-gray-400">No validation criteria available.</p>

  return (
    <div className="space-y-5">
      <ListBlock title="Success criteria" items={validation.success_criteria} variant="success" />
      <ListBlock title="Failure modes" items={validation.failure_modes} variant="danger" />
      <ListBlock title="Controls" items={validation.controls} variant="neutral" />

      {validation.statistical_approach && (
        <div>
          <h4 className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Statistical approach</h4>
          <p className="text-sm text-gray-700 leading-relaxed">{validation.statistical_approach}</p>
        </div>
      )}
    </div>
  )
}
