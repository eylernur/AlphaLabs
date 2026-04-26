export default function TimelineView({ timeline }) {
  if (!timeline?.length) return <p className="text-sm text-gray-400">No timeline available.</p>

  const totalDays = timeline.reduce((sum, ph) => sum + (ph.duration_days ?? 0), 0)

  return (
    <div className="space-y-5">
      <div className="flex items-baseline gap-2 text-sm text-gray-500">
        <span className="font-semibold text-gray-900 text-base">{totalDays} days</span>
        <span>total estimated duration</span>
      </div>

      <ol className="relative border-l-2 border-gray-100 ml-3 space-y-6">
        {timeline.map((phase, i) => (
          <li key={i} className="ml-5">
            <span className="absolute -left-2.5 w-5 h-5 rounded-full bg-gray-900 flex items-center justify-center">
              <span className="text-white text-xs font-bold">{phase.phase ?? i + 1}</span>
            </span>
            <div className="flex items-center gap-3 mb-1">
              <h3 className="text-sm font-semibold text-gray-900">{phase.name}</h3>
              <span className="text-xs text-gray-400 bg-gray-100 px-2 py-0.5 rounded-full">
                {phase.duration_days} day{phase.duration_days !== 1 ? 's' : ''}
              </span>
            </div>

            {phase.dependencies?.length > 0 && (
              <p className="text-xs text-gray-400 mb-1.5">
                Depends on: {phase.dependencies.join(', ')}
              </p>
            )}

            {phase.milestones?.length > 0 && (
              <ul className="space-y-0.5">
                {phase.milestones.map((m, j) => (
                  <li key={j} className="flex gap-2 text-sm text-gray-600">
                    <span className="text-green-500 flex-shrink-0">✓</span>
                    <span>{m}</span>
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ol>
    </div>
  )
}
