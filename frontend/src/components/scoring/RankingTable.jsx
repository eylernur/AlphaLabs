import { useState } from 'react'
import ScoreCard from './ScoreCard'
import NoveltyBadge from '../qc/NoveltyBadge'
import clsx from 'clsx'

export default function RankingTable({ results, recommendedIds = [], onSelectPlan, expandedId }) {
  const [sortKey, setSortKey] = useState('overall_rank')
  const [sortAsc, setSortAsc] = useState(true)

  const toggleSort = (key) => {
    if (sortKey === key) setSortAsc(a => !a)
    else { setSortKey(key); setSortAsc(true) }
  }

  const sorted = [...results].sort((a, b) => {
    const aVal = a.score?.[sortKey] ?? a[sortKey] ?? 9999
    const bVal = b.score?.[sortKey] ?? b[sortKey] ?? 9999
    return sortAsc ? aVal - bVal : bVal - aVal
  })

  const SortHeader = ({ label, field }) => (
    <th
      className="pb-2 text-left text-xs font-medium text-gray-500 cursor-pointer hover:text-gray-900 select-none"
      onClick={() => toggleSort(field)}
    >
      {label} {sortKey === field ? (sortAsc ? '↑' : '↓') : ''}
    </th>
  )

  return (
    <div className="rounded-xl border border-gray-200 bg-white overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b border-gray-200">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 w-12">#</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500">Hypothesis</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 hidden md:table-cell">Novelty</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 hidden lg:table-cell w-56">Scores</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 hidden md:table-cell">Budget</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {sorted.map((r) => {
              const isRecommended = recommendedIds.includes(r.hypothesis_id)
              const isExpanded = expandedId === r.hypothesis_id

              return (
                <tr
                  key={r.hypothesis_id}
                  className={clsx(
                    'transition-colors',
                    isRecommended ? 'bg-green-50' : 'hover:bg-gray-50'
                  )}
                >
                  <td className="px-4 py-4">
                    <div className="flex items-center gap-1">
                      <span className={clsx(
                        'text-lg font-bold',
                        r.score?.overall_rank === 1 ? 'text-amber-500' : 'text-gray-400'
                      )}>
                        {r.score?.overall_rank ?? '—'}
                      </span>
                      {isRecommended && (
                        <span className="text-xs bg-green-100 text-green-700 px-1.5 py-0.5 rounded font-medium">
                          ✓
                        </span>
                      )}
                    </div>
                  </td>

                  <td className="px-4 py-4 max-w-xs">
                    <p className="text-gray-900 text-sm leading-snug line-clamp-3">
                      {r.raw_text}
                    </p>
                    {r.score?.recommendation_summary && (
                      <p className="text-xs text-gray-400 mt-1 line-clamp-2">
                        {r.score.recommendation_summary}
                      </p>
                    )}
                  </td>

                  <td className="px-4 py-4 hidden md:table-cell">
                    {r.qc_result?.novelty_signal && (
                      <NoveltyBadge signal={r.qc_result.novelty_signal} />
                    )}
                  </td>

                  <td className="px-4 py-4 hidden lg:table-cell w-56">
                    <ScoreCard score={r.score} />
                  </td>

                  <td className="px-4 py-4 hidden md:table-cell text-sm text-gray-600">
                    {r.plan?.budget?.total_estimate ?? '—'}
                  </td>

                  <td className="px-4 py-4">
                    <button
                      onClick={() => onSelectPlan(r.hypothesis_id)}
                      className="text-xs font-medium text-gray-500 hover:text-gray-900 border border-gray-200 px-2.5 py-1 rounded-md hover:bg-white transition-colors"
                    >
                      {isExpanded ? 'Close' : 'View plan'}
                    </button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
