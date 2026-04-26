import { useEffect, useState } from 'react'
import ExperimentCard from '../components/library/ExperimentCard'
import { getLibrary } from '../services/api'

export default function Library() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [search, setSearch] = useState('')
  const [filterType, setFilterType] = useState('all')

  useEffect(() => {
    getLibrary()
      .then(data => setItems(data.items || []))
      .catch(() => setError('Failed to load library'))
      .finally(() => setLoading(false))
  }, [])

  const experimentTypes = ['all', ...new Set(items.map(i => i.experiment_type).filter(Boolean))]

  const filtered = items.filter(item => {
    const matchesSearch = !search || item.raw_text.toLowerCase().includes(search.toLowerCase())
    const matchesType = filterType === 'all' || item.experiment_type === filterType
    return matchesSearch && matchesType
  })

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold mb-1">Experiment Library</h1>
          <p className="text-gray-500 text-sm">
            All completed experiment plans. View, edit, or select for PI ranking.
          </p>
        </div>
        <a
          href="/"
          className="shrink-0 text-sm font-medium bg-gray-900 text-white px-4 py-2 rounded-lg hover:bg-gray-700 transition-colors"
        >
          + New experiment
        </a>
      </div>

      {/* Filters */}
      {items.length > 0 && (
        <div className="flex gap-3 flex-wrap">
          <input
            type="text"
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search hypotheses…"
            className="flex-1 min-w-48 rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-gray-900"
          />
          <div className="flex gap-1 flex-wrap">
            {experimentTypes.map(type => (
              <button
                key={type}
                onClick={() => setFilterType(type)}
                className={`text-xs px-3 py-1.5 rounded-full border transition-colors ${
                  filterType === type
                    ? 'bg-gray-900 text-white border-gray-900'
                    : 'border-gray-200 text-gray-600 hover:border-gray-400'
                }`}
              >
                {type === 'all' ? 'All types' : type}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* States */}
      {loading && (
        <div className="flex items-center gap-3 text-sm text-gray-400">
          <div className="w-4 h-4 rounded-full border-2 border-gray-200 border-t-gray-500 animate-spin" />
          Loading experiments…
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {!loading && !error && items.length === 0 && (
        <div className="rounded-xl border border-dashed border-gray-300 p-12 text-center">
          <p className="text-gray-500 text-sm mb-3">No experiments yet.</p>
          <a
            href="/"
            className="text-sm font-medium text-gray-900 underline underline-offset-2"
          >
            Run your first hypothesis →
          </a>
        </div>
      )}

      {!loading && filtered.length === 0 && items.length > 0 && (
        <p className="text-sm text-gray-400">No experiments match your search.</p>
      )}

      {/* Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {filtered.map(item => (
          <ExperimentCard key={item.hypothesis_id} item={item} />
        ))}
      </div>
    </div>
  )
}
