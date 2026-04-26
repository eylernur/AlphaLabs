export default function ProtocolSection({ steps }) {
  if (!steps?.length) return <p className="text-sm text-gray-400">No protocol steps available.</p>

  return (
    <ol className="space-y-6">
      {steps.map((step, i) => (
        <li key={i} className="flex gap-4">
          <div className="flex-shrink-0 w-7 h-7 rounded-full bg-gray-900 text-white text-xs font-semibold flex items-center justify-center mt-0.5">
            {step.step ?? i + 1}
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-3 mb-1">
              <h3 className="text-sm font-semibold text-gray-900">{step.title}</h3>
              {step.duration && (
                <span className="text-xs text-gray-400 bg-gray-100 px-2 py-0.5 rounded-full whitespace-nowrap">
                  {step.duration}
                </span>
              )}
            </div>
            <p className="text-sm text-gray-700 leading-relaxed">{step.description}</p>
            {step.critical_notes && (
              <div className="mt-2 flex gap-2 text-xs text-amber-700 bg-amber-50 border border-amber-100 rounded-md px-3 py-2">
                <span className="flex-shrink-0 font-semibold">Note</span>
                <span>{step.critical_notes}</span>
              </div>
            )}
          </div>
        </li>
      ))}
    </ol>
  )
}
