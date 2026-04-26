const PLACEHOLDER = `e.g. "Administering 500 mg/day quercetin to C57BL/6 mice for 4 weeks will reduce intestinal permeability (FITC-dextran flux) by >30% compared to vehicle control, via tight-junction upregulation."`

export default function HypothesisInput({
  value,
  onChange,
  onSubmit,
  isLoading,
  isDone,
  onReset,
  hasResult,
}) {
  const canSubmit = value.trim().length > 0 && !isLoading && !isDone
  const showReset = hasResult || isLoading || isDone

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && canSubmit) {
      onSubmit()
    }
  }

  return (
    <div className="space-y-3">
      <div className="relative">
        <textarea
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={PLACEHOLDER}
          disabled={isLoading}
          rows={4}
          className="w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm text-gray-900 placeholder-gray-400 resize-none focus:outline-none focus:ring-2 focus:ring-gray-900 focus:border-transparent disabled:bg-gray-50 disabled:text-gray-500 transition-colors"
        />
        {isLoading && !isDone && (
          <div className="absolute top-3 right-3">
            <div className="w-4 h-4 rounded-full border-2 border-gray-200 border-t-gray-600 animate-spin" />
          </div>
        )}
        {isDone && (
          <div className="absolute top-3 right-3 text-green-600 text-sm font-medium flex items-center gap-1">
            <span>✓</span>
          </div>
        )}
      </div>

      <div className="flex items-center gap-2">
        <button
          onClick={onSubmit}
          disabled={!canSubmit}
          className="px-5 py-2 rounded-lg bg-gray-900 text-white text-sm font-medium hover:bg-gray-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          {isDone ? 'Done ✓' : isLoading ? 'Running…' : 'Analyse hypothesis'}
        </button>

        {showReset && (
          <button
            onClick={onReset}
            className="px-4 py-2 rounded-lg border border-gray-200 text-sm text-gray-600 hover:bg-gray-50 transition-colors"
          >
            Reset
          </button>
        )}

        <span className="ml-auto text-xs text-gray-400 hidden sm:block">
          ⌘ Enter to submit
        </span>
      </div>
    </div>
  )
}
