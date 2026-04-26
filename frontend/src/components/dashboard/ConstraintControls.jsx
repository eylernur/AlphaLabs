import clsx from 'clsx'

export default function ConstraintControls({
  maxN,
  nExperiments,
  budgetLimit,
  onNChange,
  onBudgetChange,
  onGetRecommendation,
  isLoading,
}) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-6 space-y-5">
      <div>
        <h2 className="font-medium text-gray-900 mb-1">PI constraints</h2>
        <p className="text-sm text-gray-500">Set your limits, then get an AI-powered recommendation.</p>
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* N experiments */}
        <div className="space-y-2">
          <label className="text-sm font-medium text-gray-700">
            Experiments to run: <strong>{nExperiments}</strong>
          </label>
          <input
            type="range"
            min={1}
            max={maxN}
            value={nExperiments}
            onChange={e => onNChange(Number(e.target.value))}
            className="w-full accent-gray-900"
          />
          <div className="flex justify-between text-xs text-gray-400">
            <span>1</span>
            <span>{maxN}</span>
          </div>
        </div>

        {/* Budget */}
        <div className="space-y-2">
          <label className="text-sm font-medium text-gray-700">Budget limit (USD)</label>
          <div className="flex gap-2 items-center">
            <span className="text-gray-400 text-sm">$</span>
            <input
              type="number"
              min={0}
              step={1000}
              value={budgetLimit ?? ''}
              onChange={e => onBudgetChange(e.target.value ? Number(e.target.value) : null)}
              placeholder="No limit"
              className="flex-1 rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-gray-900"
            />
          </div>
        </div>
      </div>

      <button
        onClick={onGetRecommendation}
        disabled={isLoading}
        className={clsx(
          'w-full py-2.5 rounded-lg text-sm font-medium transition-colors',
          isLoading
            ? 'bg-gray-100 text-gray-400 cursor-not-allowed'
            : 'bg-gray-900 text-white hover:bg-gray-700'
        )}
      >
        {isLoading ? 'Generating recommendation…' : 'Get AI recommendation →'}
      </button>
    </div>
  )
}
