const SIGNAL_CONFIG = {
  not_found: {
    label: 'Novel — no prior protocol found',
    className: 'bg-green-50 text-green-700 border-green-200',
    dot: 'bg-green-500',
  },
  similar_exists: {
    label: 'Similar work exists',
    className: 'bg-amber-50 text-amber-700 border-amber-200',
    dot: 'bg-amber-500',
  },
  exact_match: {
    label: 'Exact match found',
    className: 'bg-red-50 text-red-700 border-red-200',
    dot: 'bg-red-500',
  },
}

// Accepts either `noveltySignal` (QCResult) or `signal` (RankingTable) prop
export default function NoveltyBadge({ noveltySignal, signal }) {
  const config = SIGNAL_CONFIG[noveltySignal ?? signal]
  if (!config) return null

  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full border ${config.className}`}>
      <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${config.dot}`} />
      {config.label}
    </span>
  )
}
